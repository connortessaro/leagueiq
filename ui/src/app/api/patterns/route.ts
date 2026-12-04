import { createOpenAI } from "@ai-sdk/openai";
import { generateText } from "ai";
import { PATTERNS } from "@/lib/deaths";
import { repeatedRules } from "@/lib/patterns";
import { currentVerdict } from "@/lib/queries";
import { verdictText } from "@/lib/verdict";

export const maxDuration = 60;

let cached: { at: number; text: string; key: string } | null = null;
const TTL_MS = 5 * 60 * 1000;

function signature(rules: { rule_name: string; games: number }[]) {
  return rules.map((r) => `${r.rule_name}:${r.games}`).join(",");
}

export async function GET(request: Request) {
  const rules = repeatedRules();
  if (rules.length === 0) {
    return Response.json({ summary: null, rules });
  }

  const verdict = currentVerdict();
  const key = `${signature(rules)}|${verdict ? verdictText(verdict) : ""}`;
  if (cached && cached.at > Date.now() - TTL_MS && cached.key === key) {
    return Response.json({ summary: cached.text, rules, cached: true });
  }

  const provider = createOpenAI({
    apiKey: process.env.LLM_API_KEY ?? "",
    baseURL: process.env.LLM_BASE_URL ?? "https://ai-gateway.vercel.sh/v1",
  });

  const prompt = [
    "You are a League of Legends coach. You analyzed the player's recent games.",
    "These analysis-engine findings repeated across games:",
    ...rules.map(
      (r) =>
        `- ${r.rule_name} (fired in ${r.games} games, severity ${r.severity})`,
    ),
    "",
    ...(verdict
      ? [
          "",
          `The player's main problem, from how they died, is ${verdictText(verdict)}`,
          `The rule for it: ${PATTERNS[verdict.pattern].rule}`,
          "Treat that as the main problem. Do not name a different one.",
        ]
      : []),
    "",
    "Write ONE short paragraph (3-5 sentences): explain how the repeated findings",
    "connect to the main problem, why it keeps happening, and one concrete thing",
    "to change next game.",
  ].join("\n");

  try {
    const result = await generateText({
      model: provider.chat(process.env.LEAGUEIQ_LIVE_MODEL ?? "glm-5.3-flash"),
      prompt,
      abortSignal: request.signal,
    });
    cached = { at: Date.now(), text: result.text, key };
    return Response.json({ summary: result.text, rules });
  } catch (error) {
    console.error("The patterns summary model call failed:", error);
    return Response.json(
      {
        summary: null,
        rules,
        error: "The coaching summary could not be written. Try again later.",
      },
      { status: 502 },
    );
  }
}
