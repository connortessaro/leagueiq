import {
  convertToModelMessages,
  stepCountIs,
  streamText,
  tool,
  type UIMessage,
} from "ai";
import { createOpenAI } from "@ai-sdk/openai";
import { z } from "zod";
import { myDeaths, readTable, storedTablesText } from "@/lib/coach-tools";
import { STORED_TABLES } from "@/lib/data-table";
import { rows } from "@/lib/db";
import { PATTERNS } from "@/lib/deaths";
import { currentVerdict } from "@/lib/queries";
import { verdictText } from "@/lib/verdict";
import { MAX_QUERY_ROWS, QUERY_OPS } from "@/lib/table-query";

const provider = createOpenAI({
  apiKey: process.env.LLM_API_KEY ?? "",
  baseURL: process.env.LLM_BASE_URL ?? "https://ai-gateway.vercel.sh/v1",
});

export const maxDuration = 60;

function recentMatches() {
  return rows(
    `SELECT match_id, champion_name, kills, deaths, assists, win,
            game_cs_per_minute, vision_score, gold_diff_at_15, level_at_10
     FROM matches ORDER BY match_date DESC LIMIT 10`,
  );
}

function openFocus() {
  return rows(
    `SELECT rule_name, text FROM focus_items WHERE status = 'open'
     ORDER BY id DESC LIMIT 1`,
  );
}

function recentReviews() {
  return rows(
    `SELECT match_id, review, focus_rule, coach_lines FROM reviews
     ORDER BY created_at DESC LIMIT 5`,
  );
}

const COACH_SYSTEM = `You are Connor's personal League of Legends coach.
You have tools to read his match history, current focus drill, past
reviews, every death with its diagnosis, and any stored table. Check the
data before you answer. Coach like a sports coach: one drill at a time,
concrete corrections, no praise padding. Keep answers under 150 words
unless asked for detail. Tool results are shown to Connor as tables, so
do not repeat the rows; say what they mean. When a result has counts,
use those numbers and never count rows yourself.`;

export async function POST(request: Request) {
  const { messages } = (await request.json()) as { messages: UIMessage[] };

  const tablesText = storedTablesText();
  const verdict = currentVerdict();
  const verdictLine = verdict
    ? `\n\nConnor's main problem, from how he died in recent games, is ${verdictText(verdict)} The rule for it: ${PATTERNS[verdict.pattern].rule} The dashboard shows this same main problem on every page. Coach toward it. Do not name a different main problem or invent a new drill unless he asks.`
    : "";
  const result = streamText({
    stopWhen: stepCountIs(8),
    model: provider.chat(process.env.LEAGUEIQ_LIVE_MODEL ?? "glm-5.3-flash"),
    system: COACH_SYSTEM + verdictLine,
    messages: await convertToModelMessages(messages),
    tools: {
      recent_matches: tool({
        description: "Connor's last 10 stored matches with stats",
        inputSchema: z.object({}),
        execute: async () => recentMatches(),
      }),
      current_focus: tool({
        description: "The drill Connor is currently working on",
        inputSchema: z.object({}),
        execute: async () => openFocus(),
      }),
      past_reviews: tool({
        description: "Recent post-game reviews and coach interventions",
        inputSchema: z.object({}),
        execute: async () => recentReviews(),
      }),
      my_deaths: tool({
        description:
          "Every death of Connor's in his most recent Riot games, newest game first: the game, the time, the diagnosed pattern (lane death, caught alone, outnumbered, teamfight, lost an even fight), map region, killer, number of assists, and distance to the nearest teammate. Also returns exact counts: total, byPattern and byKiller.",
        inputSchema: z.object({
          last_games: z
            .number()
            .int()
            .min(1)
            .max(50)
            .describe("How many recent games to look at"),
        }),
        execute: async ({ last_games }) => myDeaths(last_games),
      }),
      read_table: tool({
        description: `Read rows from one stored table, read-only, at most ${MAX_QUERY_ROWS} rows, newest first unless order_by is given. Timestamps in champion_kills, ward_events and item_purchases are milliseconds of game time. Tables and columns:\n${tablesText}`,
        inputSchema: z.object({
          table: z.enum(STORED_TABLES as [string, ...string[]]),
          columns: z.array(z.string()).optional(),
          where: z
            .array(
              z.object({
                column: z.string(),
                op: z.enum(QUERY_OPS),
                value: z.union([
                  z.string(),
                  z.number(),
                  z.array(z.union([z.string(), z.number()])),
                ]),
              }),
            )
            .optional(),
          order_by: z.string().optional(),
          descending: z.boolean().optional(),
          limit: z.number().int().min(1).max(MAX_QUERY_ROWS).optional(),
        }),
        execute: async ({ order_by, ...query }) =>
          readTable({ ...query, orderBy: order_by }),
      }),
    },
  });

  return result.toUIMessageStreamResponse();
}
