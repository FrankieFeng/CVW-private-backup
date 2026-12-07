/*
Copyright (C) BABEC. All rights reserved.
Copyright (C) THL A29 Limited, a Tencent company. All rights reserved.

SPDX-License-Identifier: Apache-2.0
*/

package wasmer

import (
	//"chainmaker.org/chainmaker/protocol/v2"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"sync/atomic"
	"time"

	"chainmaker.org/chainmaker/common/v2/random/uuid"
	"chainmaker.org/chainmaker/logger/v2"
	commonPb "chainmaker.org/chainmaker/pb-go/v2/common"
	"chainmaker.org/chainmaker/utils/v2"
	wasmergo "chainmaker.org/chainmaker/vm-wasmer/v2/wasmer-go"
)

const (
	// refresh vmPool time, use for grow or shrink
	defaultRefreshTime = time.Hour * 12

	// the max pool size for every contract
	defaultMaxSize = 100
	// the min pool size
	defaultMinSize = 5
	// grow pool size
	defaultChangeSize = 5
	// if get instance avg time greater than this value, should grow pool, Millisecond as unit
	defaultDelayTolerance = 10
	// if apply times greater than this value, should grow pool
	defaultApplyThreshold = 100
	// if wasmer instance invoke error more than N times, should close and discard this instance
	defaultDiscardCount = 10
	// max recycled wasiEnvs kept per contract pool. Cap is a safety net against
	// unbounded Tokio runtime accumulation if release/acquire ordering regresses;
	// steady-state freelist stays near concurrent discard depth (≤ pool size).
	defaultWasiFreelistMax = 10
)

var (
	newInstanceTime = float64(0)
)

// OpCode，wasm运算符表，在计算gas时是依据这些运算指令计算
const (
	Unreachable        wasmergo.Opcode = 0
	Nop                                = 1
	Block                              = 2
	Loop                               = 3
	If                                 = 4
	Else                               = 5
	Try                                = 6
	Catch                              = 7
	CatchAll                           = 8
	Delegate                           = 9
	Throw                              = 10
	Rethrow                            = 11
	Unwind                             = 12
	End                                = 13
	Br                                 = 14
	BrIf                               = 15
	BrTable                            = 16
	Return                             = 17
	Call                               = 18
	CallIndirect                       = 19
	ReturnCall                         = 20
	ReturnCallIndirect                 = 21
	Drop                               = 22
	Select                             = 23
	TypedSelect                        = 24
	LocalGet                           = 25
	LocalSet                           = 26
	LocalTee                           = 27
	GlobalGet                          = 28
	GlobalSet                          = 29
	I32Load                            = 30
	I64Load                            = 31
	F32Load                            = 32
	F64Load                            = 33
	I32Load8S                          = 34
	I32Load8U                          = 35
	I32Load16S                         = 36
	I32Load16U                         = 37
	I64Load8S                          = 38
	I64Load8U                          = 39
	I64Load16S                         = 40
	I64Load16U                         = 41
	I64Load32S                         = 42
	I64Load32U                         = 43
	I32Store                           = 44
	I64Store                           = 45
	F32Store                           = 46
	F64Store                           = 47
	I32Store8                          = 48
	I32Store16                         = 49
	I64Store8                          = 50
	I64Store16                         = 51
	I64Store32                         = 52
	MemorySize                         = 53
	MemoryGrow                         = 54
	I32Const                           = 55
	I64Const                           = 56
	F32Const                           = 57
	F64Const                           = 58
	RefNull                            = 59
	RefIsNull                          = 60
	RefFunc                            = 61
	I32Eqz                             = 62
	I32Eq                              = 63
	I32Ne                              = 64
	I32LtS                             = 65
	I32LtU                             = 66
	I32GtS                             = 67
	I32GtU                             = 68
	I32LeS                             = 69
	I32LeU                             = 70
	I32GeS                             = 71
	I32GeU                             = 72
	I64Eqz                             = 73
	I64Eq                              = 74
	I64Ne                              = 75
	I64LtS                             = 76
	I64LtU                             = 77
	I64GtS                             = 78
	I64GtU                             = 79
	I64LeS                             = 80
	I64LeU                             = 81
	I64GeS                             = 82
	I64GeU                             = 83
	F32Eq                              = 84
	F32Ne                              = 85
	F32Lt                              = 86
	F32Gt                              = 87
	F32Le                              = 88
	F32Ge                              = 89
	F64Eq                              = 90
	F64Ne                              = 91
	F64Lt                              = 92
	F64Gt                              = 93
	F64Le                              = 94
	F64Ge                              = 95
	I32Clz                             = 96
	I32Ctz                             = 97
	I32Popcnt                          = 98
	I32Add                             = 99
	I32Sub                             = 100
	I32Mul                             = 101
	I32DivS                            = 102
	I32DivU                            = 103
	I32RemS                            = 104
	I32RemU                            = 105
	I32And                             = 106
	I32Or                              = 107
	I32Xor                             = 108
	I32Shl                             = 109
	I32ShrS                            = 110
	I32ShrU                            = 111
	I32Rotl                            = 112
	I32Rotr                            = 113
	I64Clz                             = 114
	I64Ctz                             = 115
	I64Popcnt                          = 116
	I64Add                             = 117
	I64Sub                             = 118
	I64Mul                             = 119
	I64DivS                            = 120
	I64DivU                            = 121
	I64RemS                            = 122
	I64RemU                            = 123
	I64And                             = 124
	I64Or                              = 125
	I64Xor                             = 126
	I64Shl                             = 127
	I64ShrS                            = 128
	I64ShrU                            = 129
	I64Rotl                            = 130
	I64Rotr                            = 131
	F32Abs                             = 132
	F32Neg                             = 133
	F32Ceil                            = 134
	F32Floor                           = 135
	F32Trunc                           = 136
	F32Nearest                         = 137
	F32Sqrt                            = 138
	F32Add                             = 139
	F32Sub                             = 140
	F32Mul                             = 141
	F32Div                             = 142
	F32Min                             = 143
	F32Max                             = 144
	F32Copysign                        = 145
	F64Abs                             = 146
	F64Neg                             = 147
	F64Ceil                            = 148
	F64Floor                           = 149
	F64Trunc                           = 150
	F64Nearest                         = 151
	F64Sqrt                            = 152
	F64Add                             = 153
	F64Sub                             = 154
	F64Mul                             = 155
	F64Div                             = 156
	F64Min                             = 157
	F64Max                             = 158
	F64Copysign                        = 159
	I32WrapI64                         = 160
	I32TruncF32S                       = 161
	I32TruncF32U                       = 162
	I32TruncF64S                       = 163
	I32TruncF64U                       = 164
	I64ExtendI32S                      = 165
	I64ExtendI32U                      = 166
	I64TruncF32S                       = 167
	I64TruncF32U                       = 168
	I64TruncF64S                       = 169
	I64TruncF64U                       = 170
	F32ConvertI32S                     = 171
	F32ConvertI32U                     = 172
	F32ConvertI64S                     = 173
	F32ConvertI64U                     = 174
	F32DemoteF64                       = 175
	F64ConvertI32S                     = 176
	F64ConvertI32U                     = 177
	F64ConvertI64S                     = 178
	F64ConvertI64U                     = 179
	F64PromoteF32                      = 180
	I32ReinterpretF32                  = 181
	I64ReinterpretF64                  = 182
	F32ReinterpretI32                  = 183
	F64ReinterpretI64                  = 184
	I32Extend8S                        = 185
	I32Extend16S                       = 186
	I64Extend8S                        = 187
	I64Extend16S                       = 188
	I64Extend32S                       = 189
	I32TruncSatF32S                    = 190
	I32TruncSatF32U                    = 191
	I32TruncSatF64S                    = 192
	I32TruncSatF64U                    = 193
	I64TruncSatF32S                    = 194
	I64TruncSatF32U                    = 195
	I64TruncSatF64S                    = 196
	I64TruncSatF64U                    = 197
	MemoryInit                         = 198
	DataDrop                           = 199
	MemoryCopy                         = 200
	MemoryFill                         = 201
	TableInit                          = 202
	ElemDrop                           = 203
	TableCopy                          = 204
	TableFill                          = 205
	TableGet                           = 206
	TableSet                           = 207
	TableGrow                          = 208
	// REVIEW
	OpTableSize               = 209
	MemoryAtomicNotify        = 210
	MemoryAtomicWait32        = 211
	MemoryAtomicWait64        = 212
	AtomicFence               = 213
	I32AtomicLoad             = 214
	I64AtomicLoad             = 215
	I32AtomicLoad8U           = 216
	I32AtomicLoad16U          = 217
	I64AtomicLoad8U           = 218
	I64AtomicLoad16U          = 219
	I64AtomicLoad32U          = 220
	I32AtomicStore            = 221
	I64AtomicStore            = 222
	I32AtomicStore8           = 223
	I32AtomicStore16          = 224
	I64AtomicStore8           = 225
	I64AtomicStore16          = 226
	I64AtomicStore32          = 227
	I32AtomicRmwAdd           = 228
	I64AtomicRmwAdd           = 229
	I32AtomicRmw8AddU         = 230
	I32AtomicRmw16AddU        = 231
	I64AtomicRmw8AddU         = 232
	I64AtomicRmw16AddU        = 233
	I64AtomicRmw32AddU        = 234
	I32AtomicRmwSub           = 235
	I64AtomicRmwSub           = 236
	I32AtomicRmw8SubU         = 237
	I32AtomicRmw16SubU        = 238
	I64AtomicRmw8SubU         = 239
	I64AtomicRmw16SubU        = 240
	I64AtomicRmw32SubU        = 241
	I32AtomicRmwAnd           = 242
	I64AtomicRmwAnd           = 243
	I32AtomicRmw8AndU         = 244
	I32AtomicRmw16AndU        = 245
	I64AtomicRmw8AndU         = 246
	I64AtomicRmw16AndU        = 247
	I64AtomicRmw32AndU        = 248
	I32AtomicRmwOr            = 249
	I64AtomicRmwOr            = 250
	I32AtomicRmw8OrU          = 251
	I32AtomicRmw16OrU         = 252
	I64AtomicRmw8OrU          = 253
	I64AtomicRmw16OrU         = 254
	I64AtomicRmw32OrU         = 255
	I32AtomicRmwXor           = 256
	I64AtomicRmwXor           = 257
	I32AtomicRmw8XorU         = 258
	I32AtomicRmw16XorU        = 259
	I64AtomicRmw8XorU         = 260
	I64AtomicRmw16XorU        = 261
	I64AtomicRmw32XorU        = 262
	I32AtomicRmwXchg          = 263
	I64AtomicRmwXchg          = 264
	I32AtomicRmw8XchgU        = 265
	I32AtomicRmw16XchgU       = 266
	I64AtomicRmw8XchgU        = 267
	I64AtomicRmw16XchgU       = 268
	I64AtomicRmw32XchgU       = 269
	I32AtomicRmwCmpxchg       = 270
	I64AtomicRmwCmpxchg       = 271
	I32AtomicRmw8CmpxchgU     = 272
	I32AtomicRmw16CmpxchgU    = 273
	I64AtomicRmw8CmpxchgU     = 274
	I64AtomicRmw16CmpxchgU    = 275
	I64AtomicRmw32CmpxchgU    = 276
	V128Load                  = 277
	V128Store                 = 278
	V128Const                 = 279
	I8x16Splat                = 280
	I8x16ExtractLaneS         = 281
	I8x16ExtractLaneU         = 282
	I8x16ReplaceLane          = 283
	I16x8Splat                = 284
	I16x8ExtractLaneS         = 285
	I16x8ExtractLaneU         = 286
	I16x8ReplaceLane          = 287
	I32x4Splat                = 288
	I32x4ExtractLane          = 289
	I32x4ReplaceLane          = 290
	I64x2Splat                = 291
	I64x2ExtractLane          = 292
	I64x2ReplaceLane          = 293
	F32x4Splat                = 294
	F32x4ExtractLane          = 295
	F32x4ReplaceLane          = 296
	F64x2Splat                = 297
	F64x2ExtractLane          = 298
	F64x2ReplaceLane          = 299
	I8x16Eq                   = 300
	I8x16Ne                   = 301
	I8x16LtS                  = 302
	I8x16LtU                  = 303
	I8x16GtS                  = 304
	I8x16GtU                  = 305
	I8x16LeS                  = 306
	I8x16LeU                  = 307
	I8x16GeS                  = 308
	I8x16GeU                  = 309
	I16x8Eq                   = 310
	I16x8Ne                   = 311
	I16x8LtS                  = 312
	I16x8LtU                  = 313
	I16x8GtS                  = 314
	I16x8GtU                  = 315
	I16x8LeS                  = 316
	I16x8LeU                  = 317
	I16x8GeS                  = 318
	I16x8GeU                  = 319
	I32x4Eq                   = 320
	I32x4Ne                   = 321
	I32x4LtS                  = 322
	I32x4LtU                  = 323
	I32x4GtS                  = 324
	I32x4GtU                  = 325
	I32x4LeS                  = 326
	I32x4LeU                  = 327
	I32x4GeS                  = 328
	I32x4GeU                  = 329
	I64x2Eq                   = 330
	I64x2Ne                   = 331
	I64x2LtS                  = 332
	I64x2GtS                  = 333
	I64x2LeS                  = 334
	I64x2GeS                  = 335
	F32x4Eq                   = 336
	F32x4Ne                   = 337
	F32x4Lt                   = 338
	F32x4Gt                   = 339
	F32x4Le                   = 340
	F32x4Ge                   = 341
	F64x2Eq                   = 342
	F64x2Ne                   = 343
	F64x2Lt                   = 344
	F64x2Gt                   = 345
	F64x2Le                   = 346
	F64x2Ge                   = 347
	V128Not                   = 348
	V128And                   = 349
	V128AndNot                = 350
	V128Or                    = 351
	V128Xor                   = 352
	V128Bitselect             = 353
	V128AnyTrue               = 354
	I8x16Abs                  = 355
	I8x16Neg                  = 356
	I8x16AllTrue              = 357
	I8x16Bitmask              = 358
	I8x16Shl                  = 359
	I8x16ShrS                 = 360
	I8x16ShrU                 = 361
	I8x16Add                  = 362
	I8x16AddSatS              = 363
	I8x16AddSatU              = 364
	I8x16Sub                  = 365
	I8x16SubSatS              = 366
	I8x16SubSatU              = 367
	I8x16MinS                 = 368
	I8x16MinU                 = 369
	I8x16MaxS                 = 370
	I8x16MaxU                 = 371
	I8x16Popcnt               = 372
	I16x8Abs                  = 373
	I16x8Neg                  = 374
	I16x8AllTrue              = 375
	I16x8Bitmask              = 376
	I16x8Shl                  = 377
	I16x8ShrS                 = 378
	I16x8ShrU                 = 379
	I16x8Add                  = 380
	I16x8AddSatS              = 381
	I16x8AddSatU              = 382
	I16x8Sub                  = 383
	I16x8SubSatS              = 384
	I16x8SubSatU              = 385
	I16x8Mul                  = 386
	I16x8MinS                 = 387
	I16x8MinU                 = 388
	I16x8MaxS                 = 389
	I16x8MaxU                 = 390
	I16x8ExtAddPairwiseI8x16S = 391
	I16x8ExtAddPairwiseI8x16U = 392
	I32x4Abs                  = 393
	I32x4Neg                  = 394
	I32x4AllTrue              = 395
	I32x4Bitmask              = 396
	I32x4Shl                  = 397
	I32x4ShrS                 = 398
	I32x4ShrU                 = 399
	I32x4Add                  = 400
	I32x4Sub                  = 401
	I32x4Mul                  = 402
	I32x4MinS                 = 403
	I32x4MinU                 = 404
	I32x4MaxS                 = 405
	I32x4MaxU                 = 406
	I32x4DotI16x8S            = 407
	I32x4ExtAddPairwiseI16x8S = 408
	I32x4ExtAddPairwiseI16x8U = 409
	I64x2Abs                  = 410
	I64x2Neg                  = 411
	I64x2AllTrue              = 412
	I64x2Bitmask              = 413
	I64x2Shl                  = 414
	I64x2ShrS                 = 415
	I64x2ShrU                 = 416
	I64x2Add                  = 417
	I64x2Sub                  = 418
	I64x2Mul                  = 419
	F32x4Ceil                 = 420
	F32x4Floor                = 421
	F32x4Trunc                = 422
	F32x4Nearest              = 423
	F64x2Ceil                 = 424
	F64x2Floor                = 425
	F64x2Trunc                = 426
	F64x2Nearest              = 427
	F32x4Abs                  = 428
	F32x4Neg                  = 429
	F32x4Sqrt                 = 430
	F32x4Add                  = 431
	F32x4Sub                  = 432
	F32x4Mul                  = 433
	F32x4Div                  = 434
	F32x4Min                  = 435
	F32x4Max                  = 436
	F32x4PMin                 = 437
	F32x4PMax                 = 438
	F64x2Abs                  = 439
	F64x2Neg                  = 440
	F64x2Sqrt                 = 441
	F64x2Add                  = 442
	F64x2Sub                  = 443
	F64x2Mul                  = 444
	F64x2Div                  = 445
	F64x2Min                  = 446
	F64x2Max                  = 447
	F64x2PMin                 = 448
	F64x2PMax                 = 449
	I32x4TruncSatF32x4S       = 450
	I32x4TruncSatF32x4U       = 451
	F32x4ConvertI32x4S        = 452
	F32x4ConvertI32x4U        = 453
	I8x16Swizzle              = 454
	I8x16Shuffle              = 455
	V128Load8Splat            = 456
	V128Load16Splat           = 457
	V128Load32Splat           = 458
	V128Load32Zero            = 459
	V128Load64Splat           = 460
	V128Load64Zero            = 461
	I8x16NarrowI16x8S         = 462
	I8x16NarrowI16x8U         = 463
	I16x8NarrowI32x4S         = 464
	I16x8NarrowI32x4U         = 465
	I16x8ExtendLowI8x16S      = 466
	I16x8ExtendHighI8x16S     = 467
	I16x8ExtendLowI8x16U      = 468
	I16x8ExtendHighI8x16U     = 469
	I32x4ExtendLowI16x8S      = 470
	I32x4ExtendHighI16x8S     = 471
	I32x4ExtendLowI16x8U      = 472
	I32x4ExtendHighI16x8U     = 473
	I64x2ExtendLowI32x4S      = 474
	I64x2ExtendHighI32x4S     = 475
	I64x2ExtendLowI32x4U      = 476
	I64x2ExtendHighI32x4U     = 477
	I16x8ExtMulLowI8x16S      = 478
	I16x8ExtMulHighI8x16S     = 479
	I16x8ExtMulLowI8x16U      = 480
	I16x8ExtMulHighI8x16U     = 481
	I32x4ExtMulLowI16x8S      = 482
	I32x4ExtMulHighI16x8S     = 483
	I32x4ExtMulLowI16x8U      = 484
	I32x4ExtMulHighI16x8U     = 485
	I64x2ExtMulLowI32x4S      = 486
	I64x2ExtMulHighI32x4S     = 487
	I64x2ExtMulLowI32x4U      = 488
	I64x2ExtMulHighI32x4U     = 489
	V128Load8x8S              = 490
	V128Load8x8U              = 491
	V128Load16x4S             = 492
	V128Load16x4U             = 493
	V128Load32x2S             = 494
	V128Load32x2U             = 495
	V128Load8Lane             = 496
	V128Load16Lane            = 497
	V128Load32Lane            = 498
	V128Load64Lane            = 499
	V128Store8Lane            = 500
	V128Store16Lane           = 501
	V128Store32Lane           = 502
	V128Store64Lane           = 503
	I8x16RoundingAverageU     = 504
	I16x8RoundingAverageU     = 505
	I16x8Q15MulrSatS          = 506
	F32x4DemoteF64x2Zero      = 507
	F64x2PromoteLowF32x4      = 508
	F64x2ConvertLowI32x4S     = 509
	F64x2ConvertLowI32x4U     = 510
	I32x4TruncSatF64x2SZero   = 511
	I32x4TruncSatF64x2UZero   = 512
)

// vmPool, each contract has a vm pool providing multiple vm instances to call
// vm pool can grow and shrink on demand
type vmPool struct {
	// the corresponding contract info
	contractId *commonPb.Contract
	byteCode   []byte
	// engine and store are shared by every instance in this contract pool.
	// The store is closed only when the pool itself shuts down.
	engine        *wasmergo.Engine
	store         *wasmergo.Store
	module        *wasmergo.Module
	copyPlan      *staticMemoryPlan
	initialMemory *wasmergo.Memory
	// wasmergo instance pool
	instances chan *wrappedInstance
	// current instance size in pool
	currentSize int32
	// use count from last refresh
	useCount int32
	// total delay (in ms) from last refresh
	totalDelay int32
	// total application count for pool grow
	// if we cannot get instance right now, applyGrowCount++
	applyGrowCount int32
	// apply signal channel
	applySignalC chan struct{}
	closeC       chan struct{}
	closeOnce    sync.Once
	// closed is closed after the refresh loop finishes pool teardown.
	closed          chan struct{}
	resetC          chan struct{}
	removeInstanceC chan struct{}
	addInstanceC    chan struct{}
	log             *logger.CMLogger
	// freeWasiEnvs recycles WASI environments across wasm instance recreate.
	// Each Finalize creates a dedicated Tokio multi-thread runtime (~nproc workers)
	// that packaged libwasmer does not reclaim on wasi_env_delete; recycling avoids
	// spawning a new runtime on every discard/grow. One wasiEnv is bound to at most
	// one live wasm instance at a time (serial reuse).
	wasiMu       sync.Mutex
	freeWasiEnvs []*wasmergo.WasiEnvironment
	// wasiEnv acquire counters (production reuse proof via system.log)
	wasiFromFreelist uint64 // atomic
	wasiFinalizeNew  uint64 // atomic
	wasiFreelistDrop uint64 // atomic: release rejected by freelist cap

	// Process isolation (optional): one warm worker per contract hosts many instances.
	processIsolation bool
	artifactPath     string
	rssLimitKB       int64
	workerMu         sync.Mutex
	worker           *processWorker
}

// wrappedInstance wraps instance with id and other info
type wrappedInstance struct {
	// id
	id string
	// wasmergo instance provided by wasmer
	wasmInstance *wasmergo.Instance
	// store is the pool's shared Store. CloseInstance must not close it.
	store *wasmergo.Store
	// wasiEnv is recycled into the pool freelist on CloseInstance.
	// It is not deleted: wasi_env_delete does not reclaim the Tokio workers.
	wasiEnv *wasmergo.WasiEnvironment
	// processWorker / processInstID set when CHAINMAKER_WASMER_PROCESS_ISOLATION=1
	processWorker *processWorker
	processInstID string
	// lastUseTime, unix timestamp in ms
	lastUseTime int64
	// createTime, unix timestamp in ms
	createTime int64
	// errCount, current instance invoke method error count
	errCount int32
	// revertMode snapshots this call's reuse decision.
	// 0 follows CM_WASMER_FORCE_NO_REUSE, 1 discards, 2 returns the instance to the pool.
	revertMode int32
	// invokeCount is how many times this instance has executed a contract call.
	invokeCount int32
}

// GetInstance get a vm instance to run contract
// should be followed by defer resetInstance
func (p *vmPool) GetInstance() *wrappedInstance {

	var instance *wrappedInstance
	// get instance from vm pool
	select {
	case instance = <-p.instances:
		// concurrency safe here
		atomic.AddInt32(&p.useCount, 1)
		instance.lastUseTime = utils.CurrentTimeMillisSeconds()
		return instance
	default:
		// nothing
	}
	if instance == nil {
		log.Debugf("can't get wrappedInstance from vmPool.")
	}

	// if we cannot get it right now, send apply signal and wait
	// add wait time to total delay
	curTimeMS1 := utils.CurrentTimeMillisSeconds()
	go func() {
		p.applySignalC <- struct{}{}
		log.Debugf("send 'applySignal' to vmPool.")
	}()

	instance = <-p.instances
	log.Debugf("got an wrappedInstance from vmPool.")
	atomic.AddInt32(&p.useCount, 1)
	curTimeMS2 := utils.CurrentTimeMillisSeconds()
	instance.lastUseTime = curTimeMS2
	elapsedTimeMS := int32(curTimeMS2 - curTimeMS1)
	atomic.AddInt32(&p.totalDelay, elapsedTimeMS)

	return instance
}

// RevertInstance put an instance back to pool. Should be called after GetInstance()
// Discard it if its error count overflow.
// Per-call revertMode, set from the contract's wasmer_instance_reuse option, wins.
// When that option was not set, CM_WASMER_FORCE_NO_REUSE!=0 (the default) discards.
func (p *vmPool) RevertInstance(instance *wrappedInstance) {
	forceNoReuse := instanceDiscardOnRevert(instance)
	if forceNoReuse || p.shouldDiscard(instance) {
		p.log.Debugf("discard instance, forceNoReuse=%v errCount=%d",
			forceNoReuse, instance.errCount)
		go func() {
			p.CloseInstance(instance)
			p.removeInstanceC <- struct{}{}
			p.addInstanceC <- struct{}{}
		}()
	} else {
		p.instances <- instance
	}
}

// NewInstance create a wasmer instance directly, for cross contract call
func (p *vmPool) NewInstance() (*wrappedInstance, error) {
	return p.newInstanceFromModule()
}

// CloseInstance closes the wasm instance and recycles its wasiEnv into the pool.
// Do not call wasi_env_delete here: packaged Wasmer does not reclaim Tokio worker
// threads after delete; freelist reuse keeps Threads flat across discard/recreate.
// The Store belongs to the pool and is closed only when the pool shuts down.
func (p *vmPool) CloseInstance(instance *wrappedInstance) {
	if instance == nil {
		return
	}
	if instance.processWorker != nil {
		p.log.Debugf("CloseInstance process site instance_id=%s", instance.id)
		p.closeProcessInstance(instance)
		p.log.Debugf("instance closed (process).")
		return
	}
	p.log.Debugf("CallDeallocate site=CloseInstance instance_id=%s", instance.id)
	if instance.wasmInstance != nil {
		if err := CallDeallocate(instance.wasmInstance); err != nil {
			p.log.Errorf("CallDeallocate(...) error: %v", err)
		}
		instance.wasmInstance.Close()
		instance.wasmInstance = nil
	}
	if instance.wasiEnv != nil {
		p.releaseWasiEnv(instance.wasiEnv)
		instance.wasiEnv = nil
	}
	// The Store belongs to the pool and is still used by other instances.
	instance.store = nil
	// CM_WASMER_CLOSE_DRAIN_TRIM: "0"/"false"/"off" skips drain+trim (A/B experiments).
	// Default: enabled (drain coroutine stack pool + glibc malloc_trim).
	if closeDrainTrimEnabled() {
		wasmergo.DrainStackPool()
		wasmergo.MallocTrim()
	}
	p.log.Debugf("instance closed.")
}

func closeDrainTrimEnabled() bool {
	v := strings.ToLower(strings.TrimSpace(os.Getenv("CM_WASMER_CLOSE_DRAIN_TRIM")))
	switch v {
	case "0", "false", "off", "no":
		return false
	default:
		return true
	}
}

func (p *vmPool) newWasiEnv(store *wasmergo.Store) (*wasmergo.WasiEnvironment, error) {
	return wasmergo.NewWasiStateBuilder("wasi-program").Finalize(store.Inner())
}

func (p *vmPool) deleteWasiEnv(env *wasmergo.WasiEnvironment) {
	if env != nil {
		env.Close()
	}
}

func (p *vmPool) acquireWasiEnv() (*wasmergo.WasiEnvironment, error) {
	key := p.contractKey()
	p.wasiMu.Lock()
	if n := len(p.freeWasiEnvs); n > 0 {
		env := p.freeWasiEnvs[n-1]
		p.freeWasiEnvs = p.freeWasiEnvs[:n-1]
		remain := len(p.freeWasiEnvs)
		p.wasiMu.Unlock()
		from := atomic.AddUint64(&p.wasiFromFreelist, 1)
		p.log.Infof("[%s] wasiEnv acquire from_freelist freelist_len=%d total_from_freelist=%d total_finalize_new=%d",
			key, remain, from, atomic.LoadUint64(&p.wasiFinalizeNew))
		return env, nil
	}
	p.wasiMu.Unlock()

	env, err := wasmergo.NewWasiStateBuilder("wasi-program").Finalize(p.store.Inner())
	if err != nil {
		return nil, err
	}
	neu := atomic.AddUint64(&p.wasiFinalizeNew, 1)
	p.log.Infof("[%s] wasiEnv acquire finalize_new freelist_len=0 total_from_freelist=%d total_finalize_new=%d",
		key, atomic.LoadUint64(&p.wasiFromFreelist), neu)
	return env, nil
}

func (p *vmPool) releaseWasiEnv(env *wasmergo.WasiEnvironment) {
	if env == nil {
		return
	}
	key := p.contractKey()
	p.wasiMu.Lock()
	if len(p.freeWasiEnvs) >= defaultWasiFreelistMax {
		p.wasiMu.Unlock()
		drop := atomic.AddUint64(&p.wasiFreelistDrop, 1)
		// Abandon excess env (GC may finalize). wasi_env_delete does not reclaim
		// Tokio workers; dropping prevents unbounded freelist growth under fault.
		p.log.Warnf("[%s] wasiEnv freelist_drop cap=%d total_drop=%d total_from_freelist=%d total_finalize_new=%d",
			key, defaultWasiFreelistMax, drop,
			atomic.LoadUint64(&p.wasiFromFreelist), atomic.LoadUint64(&p.wasiFinalizeNew))
		return
	}
	p.freeWasiEnvs = append(p.freeWasiEnvs, env)
	remain := len(p.freeWasiEnvs)
	p.wasiMu.Unlock()
	p.log.Debugf("[%s] wasiEnv release freelist_len=%d", key, remain)
}

// WasiEnvStats returns freelist reuse counters for probes / diagnostics.
func (p *vmPool) WasiEnvStats() (fromFreelist, finalizeNew, freelistDrop uint64, freelistLen int) {
	p.wasiMu.Lock()
	freelistLen = len(p.freeWasiEnvs)
	p.wasiMu.Unlock()
	return atomic.LoadUint64(&p.wasiFromFreelist),
		atomic.LoadUint64(&p.wasiFinalizeNew),
		atomic.LoadUint64(&p.wasiFreelistDrop),
		freelistLen
}

func (p *vmPool) contractKey() string {
	if p.contractId == nil {
		return "unknown"
	}
	return p.contractId.Name + "_" + p.contractId.Version
}

// 虚拟机测试相关变量
var (
	compileTime = float64(0)
)

func newVmPool(contractId *commonPb.Contract, byteCode []byte, log *logger.CMLogger) (*vmPool, error) {
	//gas成本表opcode-cost
	opmap := map[wasmergo.Opcode]uint32{
		//LocalGet:            1,
		Block:               0,
		Br:                  0,
		Call:                2,
		Catch:               1000,
		DataDrop:            1000,
		Drop:                3,
		ElemDrop:            1000,
		Else:                2,
		End:                 0,
		F32Abs:              1000,
		F32Add:              1000,
		F32Ceil:             1000,
		F32Const:            0,
		F32Copysign:         1000,
		F32DemoteF64:        1000,
		F32Div:              1000,
		F32Eq:               1000,
		F32Floor:            1000,
		F32Ge:               1000,
		F32Gt:               1000,
		F32Le:               1000,
		F32Load:             1000,
		F32Lt:               1000,
		F32Max:              1000,
		F32Min:              1000,
		F32Mul:              1000,
		F32Ne:               1000,
		F32Nearest:          1000,
		F32Neg:              1000,
		F32ReinterpretI32:   1000,
		F32Sqrt:             1000,
		F32Store:            1000,
		F32Sub:              1000,
		F32Trunc:            1000,
		F32x4Abs:            1000,
		F32x4Add:            1000,
		F32x4Div:            1000,
		F32x4Eq:             1000,
		F32x4Ge:             1000,
		F32x4Gt:             1000,
		F32x4Le:             1000,
		F32x4Lt:             1000,
		F32x4Max:            1000,
		F32x4Min:            1000,
		F32x4Mul:            1000,
		F32x4Ne:             1000,
		F32x4Neg:            1000,
		F32x4Splat:          1000,
		F32x4Sqrt:           1000,
		F32x4Sub:            1000,
		F64Abs:              1000,
		F64Add:              1000,
		F64Ceil:             1000,
		F64Const:            0,
		F64Copysign:         1000,
		F64Div:              1000,
		F64Eq:               1000,
		F64Floor:            1000,
		F64Ge:               1000,
		F64Gt:               1000,
		F64Le:               1000,
		F64Load:             1000,
		F64Lt:               1000,
		F64Max:              1000,
		F64Min:              1000,
		F64Mul:              1000,
		F64Ne:               1000,
		F64Nearest:          1000,
		F64Neg:              1000,
		F64PromoteF32:       1000,
		F64ReinterpretI64:   1000,
		F64Sqrt:             1000,
		F64Store:            1000,
		F64Sub:              1000,
		F64Trunc:            1000,
		F64x2Abs:            1000,
		F64x2Add:            1000,
		F64x2Div:            1000,
		F64x2Eq:             1000,
		F64x2Ge:             1000,
		F64x2Gt:             1000,
		F64x2Le:             1000,
		F64x2Lt:             1000,
		F64x2Max:            1000,
		F64x2Min:            1000,
		F64x2Mul:            1000,
		F64x2Ne:             1000,
		F64x2Neg:            1000,
		F64x2Splat:          1000,
		F64x2Sqrt:           1000,
		F64x2Sub:            1000,
		I16x8Add:            1000,
		I16x8Eq:             1000,
		I16x8Mul:            1000,
		I16x8Ne:             1000,
		I16x8Neg:            1000,
		I16x8Shl:            1000,
		I16x8Splat:          1000,
		I16x8Sub:            1000,
		I32Add:              1,
		I32And:              1,
		I32AtomicLoad:       1000,
		I32AtomicRmwAdd:     1000,
		I32AtomicRmwAnd:     1000,
		I32AtomicRmwCmpxchg: 1000,
		I32AtomicRmwOr:      1000,
		I32AtomicRmwSub:     1000,
		I32AtomicRmwXchg:    1000,
		I32AtomicRmwXor:     1000,
		I32AtomicStore:      1000,
		I32AtomicStore16:    1000,
		I32AtomicStore8:     1000,
		I32Clz:              105,
		I32Const:            0,
		I32Ctz:              105,
		I32Eq:               1,
		I32Eqz:              1,
		I32Load:             3,
		I32Mul:              3,
		I32Ne:               1,
		I32Or:               1,
		I32Popcnt:           3,
		I32ReinterpretF32:   3,
		I32Rotl:             2,
		I32Rotr:             2,
		I32Shl:              2,
		I32Store:            3,
		I32Store16:          3,
		I32Store8:           3,
		I32Sub:              1,
		I32WrapI64:          1,
		I32Xor:              1,
		I32x4Add:            1000,
		I32x4Eq:             1000,
		I32x4Mul:            1000,
		I32x4Ne:             1000,
		I32x4Neg:            1000,
		I32x4Shl:            1000,
		I32x4Splat:          1000,
		I32x4Sub:            1000,
		I64Add:              1,
		I64And:              1,
		I64AtomicLoad:       1000,
		I64AtomicRmwAdd:     1000,
		I64AtomicRmwAnd:     1000,
		I64AtomicRmwCmpxchg: 1000,
		I64AtomicRmwOr:      1000,
		I64AtomicRmwSub:     1000,
		I64AtomicRmwXchg:    1000,
		I64AtomicRmwXor:     1000,
		I64AtomicStore:      1000,
		I64AtomicStore16:    1000,
		I64AtomicStore32:    1000,
		I64AtomicStore8:     1000,
		I64Clz:              105,
		I64Const:            0,
		I64Ctz:              105,
		I64Eq:               1,
		I64Eqz:              1,
		I64Load:             3,
		I64Mul:              3,
		I64Ne:               1,
		I64Or:               1,
		I64Popcnt:           1,
		I64ReinterpretF64:   3,
		I64Rotl:             2,
		I64Rotr:             2,
		I64Shl:              2,
		I64Store:            3,
		I64Store16:          3,
		I64Store32:          3,
		I64Store8:           3,
		I64Sub:              1,
		I64Xor:              1,
		I64x2Add:            1000,
		I64x2Neg:            1000,
		I64x2Shl:            1000,
		I64x2Splat:          1000,
		I64x2Sub:            1000,
		I8x16Add:            1000,
		I8x16Eq:             1000,
		I8x16Ne:             1000,
		I8x16Neg:            1000,
		I8x16Shl:            1000,
		I8x16Splat:          1000,
		I8x16Sub:            1000,
		If:                  0,
		Loop:                0,
		MemoryCopy:          1000,
		MemoryFill:          1000,
		MemoryGrow:          1000,
		MemoryInit:          1000,
		MemorySize:          1000,
		Nop:                 0,
		RefFunc:             1000,
		RefNull:             1000,
		Rethrow:             1000,
		Return:              2,
		Select:              3,
		TableCopy:           1000,
		TableFill:           1000,
		TableGet:            1000,
		TableGrow:           1000,
		TableInit:           1000,
		TableSet:            1000,
		Throw:               1000,
		Try:                 1000,
		Unreachable:         0,
		V128And:             1000,
		V128Bitselect:       1000,
		V128Const:           0,
		V128Load:            1000,
		V128Not:             1000,
		V128Or:              1000,
		V128Store:           1000,
		V128Xor:             1000,
	}

	fnmap := map[string]uint32{
		"math":                  1000,
		"crypto":                1000,
		"fmt.Errorf":            1000,
		"fmt.Sprintf":           1000,
		"strconv.ParseInt":      1000,
		"strconv.FormatInt":     1000,
		"strings.Join":          1000,
		"strings.TrimRightFunc": 1000,
		"strings.TrimFunc":      1000,
		"strings.TrimSpace":     1000,
		"strings.lastIndexFunc": 1000,
	}
	config := wasmergo.NewConfig()
	fmt.Printf("opmap length %d \n", len(opmap))

	config.PushMeteringMiddleware(1e19, opmap, fnmap, "")

	//如果不设置默认上限为256页
	config.MaxPagesLimit(512)
	// Cap Cranelift compile workers to reduce NewModule RSS peak (wasmer scheme B).
	config.CompilerNumThreads(1)

	engine := wasmergo.NewEngineWithConfig(config)
	store := wasmergo.NewStore(engine)
	var module *wasmergo.Module
	initialized := false
	defer func() {
		if !initialized {
			if module != nil {
				module.Close()
			}
			store.Close()
			engine.Close()
		}
	}()
	if err := wasmergo.ValidateModule(store, byteCode); err != nil {
		return nil, fmt.Errorf("[%s_%s], byte code validation failed, err = %v", contractId.Name, contractId.Version, err)
	}

	startTime := time.Now().UnixNano()
	compileCode := byteCode
	var copyPlan *staticMemoryPlan
	isolated := processIsolationEnabled()
	// The worker receives only a serialized Module, so it needs the original data segments.
	if !isolated && os.Getenv("CM_CVW_COPY") == "1" {
		var planErr error
		copyPlan, planErr = prepareStaticMemory(byteCode, contractId, "cvw-copy-C0")
		if planErr != nil {
			return nil, planErr
		}
		compileCode = copyPlan.NoData
	}
	var err error
	module, err = wasmergo.NewModule(store, compileCode, log)
	endTime := time.Now().UnixNano()
	compileTime = float64(endTime-startTime) / 1e9
	if err != nil {
		return nil, fmt.Errorf("[%s_%s], byte code compile failed", contractId.Name, contractId.Version)
	}
	log.Debugf("[%s_%s], new module success", contractId.Name, contractId.Version)

	if copyPlan != nil {
		copyPlan.Module = module
	}
	vmPool := &vmPool{
		copyPlan:         copyPlan,
		contractId:       contractId,
		byteCode:         byteCode,
		engine:           engine,
		store:            store,
		module:           module,
		instances:        make(chan *wrappedInstance, defaultMaxSize),
		currentSize:      0,
		useCount:         0,
		totalDelay:       0,
		applyGrowCount:   0,
		applySignalC:     make(chan struct{}),
		removeInstanceC:  make(chan struct{}),
		addInstanceC:     make(chan struct{}),
		closeC:           make(chan struct{}),
		closed:           make(chan struct{}),
		resetC:           make(chan struct{}),
		log:              log,
		processIsolation: isolated,
		rssLimitKB:       processRSSLimitKB(),
	}
	if isolated {
		serialized, err := module.Serialize()
		if err != nil {
			return nil, fmt.Errorf("[%s_%s] serialize module: %w", contractId.Name, contractId.Version, err)
		}
		dir, err := os.MkdirTemp("", "wasmer-artifact-*")
		if err != nil {
			return nil, fmt.Errorf("mkdir artifact: %w", err)
		}
		vmPool.artifactPath = filepath.Join(dir, "module.artifact")
		if err := os.WriteFile(vmPool.artifactPath, serialized, 0o600); err != nil {
			vmPool.shutdownProcessWorkers()
			return nil, fmt.Errorf("write artifact: %w", err)
		}
		log.Infof("[%s_%s] process isolation on, artifact=%s rss_limit_mb=%.0f",
			contractId.Name, contractId.Version, vmPool.artifactPath, float64(vmPool.rssLimitKB)/1024)
	}

	instance, err := vmPool.newInstanceFromModule()
	if err != nil {
		vmPool.shutdownProcessWorkers()
		return nil, fmt.Errorf("[%s_%s], verify instance failed: %v", contractId.Name, contractId.Version, err)
	}
	if instance.wasmInstance != nil {
		vmPool.initialMemory, err = instance.wasmInstance.Exports.GetMemory("memory")
		if err != nil {
			vmPool.CloseInstance(instance)
			vmPool.shutdownProcessWorkers()
			return nil, fmt.Errorf("[%s_%s], byte code compile failed, %s", contractId.Name, contractId.Version, err.Error())
		}
	}

	vmPool.CloseInstance(instance)
	log.Infof("vm pool verify byteCode finish.")

	initialized = true
	go vmPool.startRefreshingLoop()
	log.Infof("vm pool startRefreshingLoop...")
	return vmPool, nil
}

// startRefreshingLoop refreshing loop manages the vm pool
// all grow and shrink operations are called here
func (p *vmPool) startRefreshingLoop() {

	refreshTimer := time.NewTimer(defaultRefreshTime)

	key := p.contractId.Name + "_" + p.contractId.Version
	for {
		select {
		case <-p.applySignalC:
			log.Debug("vmPool handling an `apply` Signal")
			p.applyGrowCount++
			if p.shouldGrow() {
				log.Debugf("vmPool should grow %v wrappedInstance.", defaultChangeSize)
				if !p.grow(defaultChangeSize) {
					continue
				}
				p.applyGrowCount = 0
				p.log.Infof("[%s] vm pool grows by %d, the current size is %d",
					key, defaultChangeSize, p.currentSize)
			}
		case <-refreshTimer.C:
			p.log.Debugf("[%s] vmPool handling an `refresh` Signal", key)
			if p.shouldGrow() {
				if !p.grow(defaultChangeSize) {
					continue
				}
				p.applyGrowCount = 0
				p.log.Infof("[%s] vm pool grows by %d, the current size is %d",
					key, defaultChangeSize, p.currentSize)
			} else if p.shouldShrink() {
				p.shrink(defaultChangeSize)
				p.log.Infof("[%s] vm pool shrinks by %d, the current size is %d",
					key, defaultChangeSize, p.currentSize)
			}

			// other go routine may modify useCount & totalDelay
			// so we use atomic operation here
			atomic.StoreInt32(&p.useCount, 0)
			atomic.StoreInt32(&p.totalDelay, 0)
			refreshTimer.Reset(defaultRefreshTime)
		case <-p.closeC:
			p.log.Debugf("[%s] vmPool handling an `close` Signal", key)
			refreshTimer.Stop()
			// Drain only instances sitting in the pool. currentSize also counts
			// instances already closed by no-reuse revert, so waiting on that
			// count blocks forever once the channel is empty.
			for {
				select {
				case instance := <-p.instances:
					if instance != nil {
						p.CloseInstance(instance)
					}
					if atomic.LoadInt32(&p.currentSize) > 0 {
						p.releaseInstanceSlot()
					}
				default:
					goto poolDrained
				}
			}
		poolDrained:
			close(p.instances)
			// Drop freelist refs; GC finalizers may call wasi_env_delete (threads
			// still may not reclaim — process is shutting this pool down).
			p.wasiMu.Lock()
			p.freeWasiEnvs = nil
			p.wasiMu.Unlock()
			p.module.Close()
			p.store.Close()
			if p.engine != nil {
				p.engine.Close()
				p.engine = nil
			}
			close(p.closed)
			return
		case <-p.resetC:
			p.log.Debugf("[%s] vmPool handling an `reset` Signal", key)
			for atomic.LoadInt32(&p.currentSize) > 0 {
				instance := <-p.instances
				p.CloseInstance(instance)
				p.releaseInstanceSlot()
			}
			close(p.instances)
			// Keep recycled wasiEnvs across reset; grow() will reuse them.
			p.instances = make(chan *wrappedInstance, defaultMaxSize)
			p.grow(defaultMinSize)
		case <-p.removeInstanceC:
			p.log.Debugf("[%s] vmPool handling an `remove instance` Signal", key)
			p.releaseInstanceSlot()
		case <-p.addInstanceC:
			p.log.Debugf("[%s] vmPool handling an `add instance` Signal", key)
			if !p.grow(1) {
				continue
			}
		}
	}
}

// shouldGrow grow vm pool when
// 1. current size + grow size <= max size, AND
// 2.1. apply count >= apply threshold, OR
// 2.2. average delay > delay tolerance (int operation here is safe)
func (p *vmPool) shouldGrow() bool {
	if p.currentSize < defaultMinSize {
		return true
	}

	if p.currentSize+defaultChangeSize <= defaultMaxSize {
		if p.applyGrowCount > defaultApplyThreshold {
			return true
		}

		if p.getAverageDelay() > int32(defaultDelayTolerance) {
			return true
		}

		if p.currentSize < int32(defaultMinSize) {
			return true
		}
	}
	return false
}

// reserveInstanceSlot claims one slot under defaultMaxSize.
// The slot is counted before the instance exists, so concurrent growers
// cannot pass the cap.
func (p *vmPool) reserveInstanceSlot() bool {
	for {
		cur := atomic.LoadInt32(&p.currentSize)
		if cur >= int32(defaultMaxSize) {
			return false
		}
		if atomic.CompareAndSwapInt32(&p.currentSize, cur, cur+1) {
			return true
		}
	}
}

func (p *vmPool) releaseInstanceSlot() {
	atomic.AddInt32(&p.currentSize, -1)
}

// grow adds instances. It returns false when the pool is closing, so the
// refresh loop can leave a full channel instead of blocking in the send.
// A full pool is not an error: creation stops once every slot is reserved.
func (p *vmPool) grow(count int32) bool {
	var created int32
	for created < count {
		if !p.reserveInstanceSlot() {
			break
		}
		instance, err := p.newInstanceFromModule()
		if err != nil || instance == nil {
			p.releaseInstanceSlot()
			break
		}
		select {
		case <-p.closeC:
			p.CloseInstance(instance)
			p.releaseInstanceSlot()
			if created > 0 {
				p.log.Infof("vm pool grow size = %d", created)
			}
			return false
		case p.instances <- instance:
			created++
		}
	}
	if created > 0 {
		p.log.Infof("vm pool grow size = %d", created)
	}
	return true
}

// shouldShrink shrink vm pool when
// 1. current size > min size, AND
// 2. average delay <= delay tolerance (int operation here is safe)
func (p *vmPool) shouldShrink() bool {
	if p.currentSize > defaultMinSize && p.getAverageDelay() <=
		int32(defaultDelayTolerance) && p.currentSize > defaultChangeSize {
		return true
	}
	return false
}

func (p *vmPool) shrink(count int32) {
	for i := int32(0); i < count; i++ {
		instance := <-p.instances
		p.CloseInstance(instance)
		p.releaseInstanceSlot()
	}
}

// shouldDiscard discard instance when
// error count times more than defaultDiscardCount
func (p *vmPool) shouldDiscard(instance *wrappedInstance) bool {
	return instance.errCount > defaultDiscardCount
	//return true
}

func (p *vmPool) NewInstanceFromByteCode() (*wrappedInstance, error) {
	vb := GetVmBridgeManager()
	wasmInstance, err := vb.NewWasmInstance(p.store, p.byteCode)
	if err != nil {
		p.log.Errorf("newInstanceFromByteCode fail: %s", err.Error())
		return nil, err
	}

	instance := &wrappedInstance{
		id:           uuid.GetUUID(),
		wasmInstance: wasmInstance,
		store:        p.store,
		lastUseTime:  utils.CurrentTimeMillisSeconds(),
		createTime:   utils.CurrentTimeMillisSeconds(),
		errCount:     0,
	}
	return instance, nil
}

func (p *vmPool) newInstanceFromModule() (*wrappedInstance, error) {
	if p.processIsolation {
		return p.newProcessIsolatedInstance()
	}
	startTime := time.Now().UnixNano()
	fmt.Printf("startNew:%d\n", startTime)
	vb := GetVmBridgeManager()
	env := CMEnvironment{
		instance: nil,
		memory:   nil,
	}

	// All instances in this pool share p.store. Do not close it on failure.
	store := p.store

	wasiEnv, err := p.acquireWasiEnv()
	if err != nil {
		return nil, fmt.Errorf("create WASI environment: %w", err)
	}

	importObject, err := wasiEnv.GenerateImportObject(store, p.module)
	if err != nil {
		p.releaseWasiEnv(wasiEnv)
		return nil, err
	}

	imports, err := vb.GetImports(store, &env, importObject)
	if imports == nil && err != nil {
		p.releaseWasiEnv(wasiEnv)
		return nil, errors.New("get imports failed when new instance from module, because of " + err.Error())
	}

	wasmInstance, err := wasmergo.NewInstanceByStore(p.module, imports, store)
	if err != nil {
		p.releaseWasiEnv(wasiEnv)
		p.log.Errorf("newInstanceFromModule fail: %s", err.Error())
		return nil, err
	}
	p.log.Debugf("newInstanceFromModule success")

	if p.copyPlan != nil {
		if err = p.copyPlan.restore(p.module, wasmInstance, p.byteCode, p.contractId, "cvw-copy-C0"); err != nil {
			wasmInstance.Close()
			p.releaseWasiEnv(wasiEnv)
			return nil, err
		}
	}
	err = wasiEnv.Initialize(store, wasmInstance)
	if err != nil {
		wasmInstance.Close()
		p.releaseWasiEnv(wasiEnv)
		return nil, err
	}
	// 如果有wasi，获取并执行 WASI start 函数
	start, _ := wasmInstance.Exports.GetWasiStartRawFunction()
	if start != nil {
		_, _ = start.Call()
		// ownedBy is nil, so Close drops the finalizer and wasm_func_t.
		// Leaving it for the finalizer retains the Native closure across GC.
		start.Close()
	}

	env.instance = wasmInstance
	env.memory, _ = wasmInstance.Exports.GetMemory("memory")

	instance := &wrappedInstance{
		id:           uuid.GetUUID(),
		wasmInstance: wasmInstance,
		store:        store,
		wasiEnv:      wasiEnv,
		lastUseTime:  utils.CurrentTimeMillisSeconds(),
		createTime:   utils.CurrentTimeMillisSeconds(),
		errCount:     0,
	}
	p.log.Infof("new instance id: %s", instance.id)
	endTime := time.Now().UnixNano()
	fmt.Printf("endNew:%d\n", endTime)
	newInstanceTime += float64(endTime-startTime) / 1e9
	return instance, nil
}

// getAverageDelay average delay calculation here maybe not so accurate due to concurrency
// but we can still use it to decide grow/shrink or not
func (p *vmPool) getAverageDelay() int32 {
	delay := atomic.LoadInt32(&p.totalDelay)
	count := atomic.LoadInt32(&p.useCount)
	if count == 0 {
		return 0
	}
	return delay / count
}

// reset the pool instances
func (p *vmPool) reset() {
	p.resetC <- struct{}{}
}

// close the pool
func (p *vmPool) close() {
	p.closeOnce.Do(func() {
		p.shutdownProcessWorkers()
		close(p.closeC)
	})
}
