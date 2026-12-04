const COUNTED_TOOLS: Record<
  string,
  { one: string; many: string; pending: string }
> = {
  recent_matches: { one: "match", many: "matches", pending: "Reading matches" },
  past_reviews: { one: "review", many: "reviews", pending: "Reading reviews" },
};

export function toolLabel(toolName: string, output: unknown): string {
  const counted = COUNTED_TOOLS[toolName];
  if (toolName === "current_focus") {
    if (!Array.isArray(output)) return "Reading current drill";
    return output.length > 0 ? "Read current drill" : "No open drill";
  }
  if (toolName === "my_deaths" || toolName === "read_table") {
    if (!isTable(output))
      return toolName === "my_deaths" ? "Reading deaths" : "Reading a table";
    const count = output.cells.length;
    const noun =
      toolName === "my_deaths"
        ? count === 1
          ? "death"
          : "deaths"
        : count === 1
          ? "row"
          : "rows";
    const from =
      "table" in output && typeof output.table === "string"
        ? ` from ${output.table}`
        : "";
    return `Read ${count} ${noun}${from}`;
  }
  if (!counted) return `Used ${toolName}`;
  if (!Array.isArray(output)) return counted.pending;
  return `Read ${output.length} ${output.length === 1 ? counted.one : counted.many}`;
}

export function isTable(
  output: unknown,
): output is {
  columns: string[];
  numeric: boolean[];
  cells: (string | null)[][];
  table?: string;
} {
  return (
    typeof output === "object" &&
    output !== null &&
    Array.isArray((output as { columns?: unknown }).columns) &&
    Array.isArray((output as { numeric?: unknown }).numeric) &&
    Array.isArray((output as { cells?: unknown }).cells)
  );
}
