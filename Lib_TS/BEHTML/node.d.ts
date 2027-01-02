// Minimal local ambient Node.js type definitions so Lib_TS/Core compiles with zero external @types/node dependency.
declare var process: {
  pid: number;
  cwd(): string;
  env: { [key: string]: string | undefined };
  argv: string[];
  exit(code?: number): never;
  platform: string;
  stdout: { write(s: string): boolean };
  stderr: { write(s: string): boolean };
  kill(pid: number, signal?: string | number): boolean;
};

declare var console: {
  log(...args: any[]): void;
  warn(...args: any[]): void;
  error(...args: any[]): void;
};

declare var __dirname: string;
declare var __filename: string;
declare var require: any;
declare var module: { exports: any };

declare class Buffer extends Uint8Array {
  static from(data: any, encoding?: string): Buffer;
  static alloc(size: number, fill?: any, encoding?: string): Buffer;
  static concat(list: Uint8Array[], totalLength?: number): Buffer;
  static byteLength(str: string | Uint8Array, encoding?: string): number;
  static isBuffer(obj: any): obj is Buffer;
  toString(encoding?: string, start?: number, end?: number): string;
  equals(otherBuffer: Uint8Array): boolean;
  subarray(begin?: number, end?: number): Buffer;
}

declare module "fs" {
  export function existsSync(p: string): boolean;
  export function readFileSync(p: string, encoding: string): string;
  export function readFileSync(p: string): Buffer;
  export function writeFileSync(p: string | number, data: string | Uint8Array, opts?: any): void;
  export function readSync(fd: number, buffer: Uint8Array, offset: number, length: number, position: number | null): number;
  export function mkdirSync(p: string, opts?: any): any;
  export function rmSync(p: string, opts?: any): void;
  export function rmdirSync(p: string, opts?: any): void;
  export function unlinkSync(p: string): void;
  export function renameSync(oldPath: string, newPath: string): void;
  export function copyFileSync(src: string, dest: string): void;
  export function readdirSync(p: string, opts?: any): any[];
  export function statSync(p: string): any;
  export function lstatSync(p: string): any;
  export function realpathSync(p: string): string;
  export function readlinkSync(p: string): string;
  export function symlinkSync(target: string, p: string, type?: string): void;
  export function openSync(p: string, flags: string | number, mode?: number): number;
  export function fsyncSync(fd: number): void;
  export function closeSync(fd: number): void;
  export function writeSync(fd: number, data: string | Uint8Array): number;
  export function mkdtempSync(prefix: string): string;
  export function chmodSync(p: string, mode: number | string): void;
  export const constants: { [key: string]: number };
}

declare module "path" {
  export const sep: string;
  export function join(...paths: string[]): string;
  export function resolve(...paths: string[]): string;
  export function dirname(p: string): string;
  export function basename(p: string, ext?: string): string;
  export function extname(p: string): string;
  export function relative(from: string, to: string): string;
  export function isAbsolute(p: string): boolean;
  export function normalize(p: string): string;
  export const posix: any;
  export const win32: any;
}

declare module "os" {
  export function tmpdir(): string;
  export function homedir(): string;
  export function platform(): string;
  export const EOL: string;
}

declare module "crypto" {
  export function randomUUID(): string;
  export function randomBytes(size: number): Buffer;
  export function createHash(algorithm: string): any;
  export function createCipheriv(algorithm: string, key: any, iv: any, options?: any): any;
  export function createDecipheriv(algorithm: string, key: any, iv: any, options?: any): any;
  export function scryptSync(password: any, salt: any, keylen: number, options?: any): Buffer;
  export function pbkdf2Sync(password: any, salt: any, iterations: number, keylen: number, digest: string): Buffer;
  export function timingSafeEqual(a: Uint8Array, b: Uint8Array): boolean;
}

declare module "assert" {
  function assert(value: any, message?: string | Error): void;
  namespace assert {
    export function ok(value: any, message?: string | Error): void;
    export function strictEqual(actual: any, expected: any, message?: string | Error): void;
    export function notStrictEqual(actual: any, expected: any, message?: string | Error): void;
    export function deepStrictEqual(actual: any, expected: any, message?: string | Error): void;
    export function notDeepStrictEqual(actual: any, expected: any, message?: string | Error): void;
    export function throws(fn: () => any, error?: any, message?: string): void;
    export function doesNotThrow(fn: () => any, message?: string): void;
    export function match(str: string, regexp: RegExp, message?: string): void;
    export function fail(message?: string | Error): never;
  }
  export = assert;
}
