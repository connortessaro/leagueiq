const COUNTED_TOOLS: Record<string, { one: string; many: string; pending: string }> = {
  recent_matches: { one: "match", many: "matches", pending: "Reading matches" },
  past_reviews: { one: "review", many: "reviews", pending: "Reading reviews" },
};

export function toolLabel(toolName: string, output: unknown): string {
  const counted = COUNTED_TOOLS[toolName];
  if (toolName === "current_focus") {
    if (!Array.isArray(output)) return "Reading current drill";
    return output.length > 0 ? "Read current drill" : "No open drill";
  }
  if (!counted) return `Used ${toolName}`;
  if (!Array.isArray(output)) return counted.pending;
  return `Read ${output.length} ${output.length === 1 ? counted.one : counted.many}`;
}
