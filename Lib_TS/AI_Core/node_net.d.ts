/**
 * Library:         node_net.d.ts
 * Family:          AI_Core
 * Module Purpose:  Minimal ambient typings for the Node network modules used by lib_bejson_AI_Core_local_guard.ts
 *                  (dns, http, https, net). Kept separate from node.d.ts so that file stays identical to Core's copy.
 * Version:         1.0.0
 * Release_Version: 320
 * Date:            2026-12-16
 * Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
 * Format_Creator:  Elton Boehnen
 * RELATIONAL_ID:   7d1c9e44-35b8-4a6f-9c02-e81f4b6a3d57
 *
 * NOTE: if your project already has @types/node, do not include this file.
 */
declare module "dns" {
  export const promises: {
    lookup(
      hostname: string,
      options: { all: true; verbatim?: boolean },
    ): Promise<Array<{ address: string; family: number }>>;
  };
}

declare module "net" {
  export function isIP(input: string): number;
}

declare module "http" {
  export interface IncomingMessage {
    statusCode?: number;
    headers: { [name: string]: string | string[] | undefined };
    on(event: string, listener: (...args: any[]) => void): IncomingMessage;
    resume(): void;
    destroy(error?: Error): void;
  }
  export interface ClientRequest {
    on(event: string, listener: (...args: any[]) => void): ClientRequest;
    end(): void;
    destroy(error?: Error): void;
  }
  export interface ServerResponse {
    writeHead(status: number, headers?: { [name: string]: string }): ServerResponse;
    end(data?: string): void;
  }
  export interface Server {
    listen(port: number, host: string, cb: () => void): Server;
    address(): { port: number } | string | null;
    close(cb?: () => void): Server;
  }
  export function request(options: any, cb: (res: IncomingMessage) => void): ClientRequest;
  export function createServer(handler: (req: { url?: string }, res: ServerResponse) => void): Server;
}

declare module "https" {
  import { IncomingMessage, ClientRequest } from "http";
  export function request(options: any, cb: (res: IncomingMessage) => void): ClientRequest;
}
