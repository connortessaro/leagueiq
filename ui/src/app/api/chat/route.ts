import {
  convertToModelMessages,
  stepCountIs,
  streamText,
  tool,
  type UIMessage,
} from "ai";
import { createOpenAI } from "@ai-sdk/openai";
import { z } from "zod";
import { rows } from "@/lib/db";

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
You have tools to read his match history, current focus drill, and past
reviews. Check the data before you answer. Coach like a sports coach:
one drill at a time, concrete corrections, no praise padding. Keep
answers under 150 words unless asked for detail.`;

export async function POST(request: Request) {
  const { messages } = (await request.json()) as { messages: UIMessage[] };

  const result = streamText({
    stopWhen: stepCountIs(5),
    model: provider.chat(process.env.LEAGUEIQ_LIVE_MODEL ?? "glm-5.3-flash"),
    system: COACH_SYSTEM,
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
    },
  });

  return result.toUIMessageStreamResponse();
}
