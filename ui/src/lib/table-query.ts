export const QUERY_OPS = ["=", "!=", "<", "<=", ">", ">=", "in"] as const;

export type QueryOp = (typeof QUERY_OPS)[number];

type Value = string | number;

export type Filter = { column: string; op: QueryOp; value: Value | Value[] };

export type TableQuery = {
  table: string;
  columns?: string[];
  where?: Filter[];
  orderBy?: string;
  descending?: boolean;
  limit?: number;
};

export const MAX_QUERY_ROWS = 50;

export type BuiltQuery = { sql: string; params: Value[] } | { error: string };

export function buildQuery(
  query: TableQuery,
  knownColumns: string[],
  tables: readonly string[],
): BuiltQuery {
  if (!tables.includes(query.table)) {
    return {
      error: `Unknown table ${query.table}. Stored tables: ${tables.join(", ")}.`,
    };
  }
  if (knownColumns.length === 0) {
    return {
      error: `The ${query.table} table is not stored in this database yet.`,
    };
  }
  const named = [
    ...(query.columns ?? []),
    ...(query.where ?? []).map((filter) => filter.column),
    ...(query.orderBy ? [query.orderBy] : []),
  ];
  const unknown = named.filter((column) => !knownColumns.includes(column));
  if (unknown.length > 0) {
    return {
      error: `Unknown column ${unknown.join(", ")} in ${query.table}. Columns: ${knownColumns.join(", ")}.`,
    };
  }

  const params: Value[] = [];
  const conditions: string[] = [];
  for (const filter of query.where ?? []) {
    if (filter.op === "in") {
      if (!Array.isArray(filter.value) || filter.value.length === 0) {
        return {
          error: `The in filter on ${filter.column} needs a list of values.`,
        };
      }
      conditions.push(
        `${filter.column} IN (${filter.value.map(() => "?").join(", ")})`,
      );
      params.push(...filter.value);
    } else {
      if (Array.isArray(filter.value)) {
        return {
          error: `The ${filter.op} filter on ${filter.column} takes one value, not a list.`,
        };
      }
      conditions.push(`${filter.column} ${filter.op} ?`);
      params.push(filter.value);
    }
  }

  const select =
    query.columns && query.columns.length > 0
      ? query.columns.join(", ")
      : knownColumns.join(", ");
  const where =
    conditions.length > 0 ? ` WHERE ${conditions.join(" AND ")}` : "";
  const order = query.orderBy
    ? `${query.orderBy} ${query.descending ? "DESC" : "ASC"}`
    : "rowid DESC";
  const limit = Math.max(
    1,
    Math.min(query.limit ?? MAX_QUERY_ROWS, MAX_QUERY_ROWS),
  );
  params.push(limit);
  return {
    sql: `SELECT ${select} FROM ${query.table}${where} ORDER BY ${order} LIMIT ?`,
    params,
  };
}
