/* tslint:disable */
/* eslint-disable */

/**
 * Detect sensitive regions from OCR words JSON:
 * [{"text":"...","x0":..,"y0":..,"x1":..,"y1":..,"conf":..},...]
 * Returns JSON array of {x0,y0,x1,y1,kind,score}.
 */
export function detect_sensitive(words_json: string, img_w: number, img_h: number): string;

/**
 * Refine a region to ink bounds using image pixels (RGBA).
 */
export function ink_bounds(rgba: Uint8Array | number[], w: number, h: number, x0: number, y0: number, x1: number, y1: number): string;

/**
 * Turn a region into a smear stroke: {path:[[x,y,w],...],width}.
 */
export function region_stroke(x0: number, y0: number, x1: number, y1: number): string;

/**
 * Render smears for many regions in one call. regions_json:
 * [{"x0":..,"y0":..,"x1":..,"y1":..},...] (already ink-refined).
 */
export function render_regions(rgba: Uint8Array | number[], w: number, h: number, regions_json: string, palette: string, seed: bigint): Uint8Array;

/**
 * Render smear. `rgba` is RGBA bytes; returns RGBA bytes.
 * path_json: [[x,y,w],...] or null; region_json: [x0,y0,x1,y1] or null.
 */
export function render_smear(rgba: Uint8Array | number[], w: number, h: number, path_json: string, region_json: string, palette: string, seed: bigint, pathwidth: number, cover_json: string): Uint8Array;

export type InitInput = RequestInfo | URL | Response | BufferSource | WebAssembly.Module;

export interface InitOutput {
    readonly memory: WebAssembly.Memory;
    readonly detect_sensitive: (a: number, b: number, c: number, d: number) => [number, number];
    readonly ink_bounds: (a: number, b: number, c: number, d: number, e: number, f: number, g: number, h: number) => [number, number];
    readonly region_stroke: (a: number, b: number, c: number, d: number) => [number, number];
    readonly render_regions: (a: number, b: number, c: number, d: number, e: number, f: number, g: number, h: number, i: bigint) => [number, number];
    readonly render_smear: (a: number, b: number, c: number, d: number, e: number, f: number, g: number, h: number, i: number, j: number, k: bigint, l: number, m: number, n: number) => [number, number];
    readonly __wbindgen_externrefs: WebAssembly.Table;
    readonly __wbindgen_malloc: (a: number, b: number) => number;
    readonly __wbindgen_realloc: (a: number, b: number, c: number, d: number) => number;
    readonly __wbindgen_free: (a: number, b: number, c: number) => void;
    readonly __wbindgen_start: () => void;
}

export type SyncInitInput = BufferSource | WebAssembly.Module;

/**
 * Instantiates the given `module`, which can either be bytes or
 * a precompiled `WebAssembly.Module`.
 *
 * @param {{ module: SyncInitInput }} module - Passing `SyncInitInput` directly is deprecated.
 *
 * @returns {InitOutput}
 */
export function initSync(module: { module: SyncInitInput } | SyncInitInput): InitOutput;

/**
 * If `module_or_path` is {RequestInfo} or {URL}, makes a request and
 * for everything else, calls `WebAssembly.instantiate` directly.
 *
 * @param {{ module_or_path: InitInput | Promise<InitInput> }} module_or_path - Passing `InitInput` directly is deprecated.
 *
 * @returns {Promise<InitOutput>}
 */
export default function __wbg_init (module_or_path?: { module_or_path: InitInput | Promise<InitInput> } | InitInput | Promise<InitInput>): Promise<InitOutput>;
