import Database from "better-sqlite3";
import path from "path";

function databasePath(): string {
  return process.env.LEAGUEIQ_DB_PATH ?? path.join(process.cwd(), "..", "match_autopsy.db");
}

let database: Database.Database | null = null;

export function getDb(): Database.Database {
  if (database === null) {
    database = new Database(databasePath(), { readonly: true, fileMustExist: true });
  }
  return database;
}

export function rows<T = Record<string, unknown>>(
  sql: string,
  params: unknown[] = [],
): T[] {
  return getDb().prepare(sql).all(...params) as T[];
}

export function tableStored(table: string): boolean {
  return (
    one("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", [
      table,
    ]) !== undefined
  );
}

export function one<T = Record<string, unknown>>(
  sql: string,
  params: unknown[] = [],
): T | undefined {
  return getDb().prepare(sql).get(...params) as T | undefined;
}
