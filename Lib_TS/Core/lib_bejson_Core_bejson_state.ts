// @bejson:mod id=bejson_state
/**
 * Library:         lib_bejson_Core_bejson_state.ts
 * Family:          Core
 * Description:     State management container for BEJSON 105a stores in TypeScript.
 * Version:         1.0.0
 * Release_Version: 350
 * Date:            2026-11-24
 * Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
 * RELATIONAL_ID:   e95aa93a-2086-43dd-b5a9-1b15137e940e
 * License:         PolyForm-Noncommercial-1.0.0
 * Module Purpose: State management container for BEJSON 105a stores in TypeScript.
 * Architecture:   BEJSON Integrity Era (105/105a/105SF + Legacy 104/104a, MFDB 1.40/1.31)
 * Format_Creator: Elton Boehnen
 */
export class BEJSONStateStore {
  private state: Record<string, any> = {};
  public get(key: string, fallback: any = null): any {
    return Object.prototype.hasOwnProperty.call(this.state, key) ? this.state[key] : fallback;
  }
  public set(key: string, value: any): void {
    this.state[key] = value;
  }
  public dump(): Record<string, any> {
    return { ...this.state };
  }
}
