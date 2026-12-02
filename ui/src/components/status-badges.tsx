import { Badge } from "@/components/ui/badge";
import {
  type MatchResult,
  drillStatus,
  drillStatusText,
  resultText,
  severityLevel,
  severityText,
} from "@/lib/format";

export function ResultBadge({ result }: { result: MatchResult }) {
  return <Badge variant={result}>{resultText(result)}</Badge>;
}

export function SeverityBadge({ severity }: { severity: number }) {
  return (
    <Badge variant={severityLevel(severity)}>{severityText(severity)}</Badge>
  );
}

export function DrillBadge({ status }: { status: string }) {
  const known = drillStatus(status);
  return (
    <Badge variant={known === "unknown" ? "drill_unknown" : known}>
      {drillStatusText(status)}
    </Badge>
  );
}
