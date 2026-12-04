import type { DrillRow } from "@/lib/queries";

export type DrillRecord = {
  ruleName: string;
  latest: DrillRow;
  drills: DrillRow[];
  passed: number;
  graded: number;
  notGraded: number;
};

function recordFor(newestFirst: DrillRow[]): DrillRecord {
  const count = (status: string) =>
    newestFirst.filter((drill) => drill.status === status).length;
  const passed = count("accomplished");
  return {
    ruleName: newestFirst[0].rule_name,
    latest: newestFirst[0],
    drills: newestFirst,
    passed,
    graded: passed + count("not_accomplished"),
    notGraded: count("unknown"),
  };
}

export function drillRecords(newestFirst: DrillRow[]): DrillRecord[] {
  const runs: DrillRow[][] = [];
  for (const drill of newestFirst) {
    const currentRun = runs.at(-1);
    if (currentRun !== undefined && currentRun[0].rule_name === drill.rule_name)
      currentRun.push(drill);
    else runs.push([drill]);
  }
  return runs.map(recordFor);
}

export function recordText(record: DrillRecord): string {
  if (record.graded === 0 && record.notGraded === 0) return "Not graded yet";
  const notGraded =
    record.notGraded === 0 ? "" : `, ${record.notGraded} not graded`;
  return `Passed ${record.passed} of ${record.graded} graded ${record.graded === 1 ? "game" : "games"}${notGraded}`;
}
