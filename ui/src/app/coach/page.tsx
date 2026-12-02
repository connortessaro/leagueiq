import type { Metadata } from "next";
import { Coach } from "@/components/coach-chat";

export const metadata: Metadata = { title: "Coach" };

export default function CoachPage() {
  return <Coach />;
}
