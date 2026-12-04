"use client";

import { useChat } from "@ai-sdk/react";
import { useRef } from "react";
import {
  Conversation,
  ConversationContent,
  ConversationEmptyState,
  ConversationScrollButton,
} from "@/components/ai-elements/conversation";
import {
  Message,
  MessageContent,
  MessageResponse,
} from "@/components/ai-elements/message";
import {
  PromptInput,
  PromptInputSubmit,
  PromptInputTextarea,
} from "@/components/ai-elements/prompt-input";
import { Tool, ToolHeader } from "@/components/ai-elements/tool";
import {
  Alert,
  AlertAction,
  AlertDescription,
  AlertTitle,
} from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { StoredTable } from "@/components/data-tables";
import { isTable, toolLabel } from "@/lib/coach";
import { MessageSquare } from "lucide-react";

const STARTER_PROMPTS = [
  "Review my last game",
  "How did I die in my last 5 games?",
  "How is my drill going?",
  "What should I work on next?",
];

type ToolPart = {
  type: string;
  state: string;
  output?: unknown;
  toolName?: string;
};

export function Coach() {
  const { messages, sendMessage, status, error, regenerate, stop } = useChat();
  const input = useRef<HTMLTextAreaElement>(null);
  const busy = status === "submitted" || status === "streaming";

  function focusInput() {
    requestAnimationFrame(() => input.current?.focus());
  }

  function send(text: string) {
    if (busy || !text.trim()) return;
    sendMessage({ text });
    focusInput();
  }

  return (
    <div className="absolute inset-0 flex flex-col">
      <Conversation className="min-h-0 flex-1" aria-busy={busy}>
        <ConversationContent className="w-full px-4 sm:px-6 lg:px-8">
          {messages.length === 0 ? (
            <ConversationEmptyState>
              <MessageSquare
                className="size-10 text-muted-foreground"
                aria-hidden="true"
              />
              <h2 className="text-lg font-semibold text-balance">
                Ask your coach
              </h2>
              <p className="max-w-prose text-sm text-pretty text-muted-foreground">
                It reads your games, your deaths, your open drill and past
                reviews before it answers, and shows you the rows it used.
              </p>
              <div className="mt-2 flex flex-wrap justify-center gap-2">
                {STARTER_PROMPTS.map((prompt) => (
                  <Button
                    key={prompt}
                    variant="outline"
                    size="sm"
                    disabled={busy}
                    onClick={() => send(prompt)}
                  >
                    {prompt}
                  </Button>
                ))}
              </div>
            </ConversationEmptyState>
          ) : (
            messages.map((message) => (
              <Message from={message.role} key={message.id}>
                <MessageContent>
                  {message.parts.map((part, i) => {
                    if (part.type === "text") {
                      return (
                        <MessageResponse key={`${message.id}-${i}`}>
                          {part.text}
                        </MessageResponse>
                      );
                    }
                    if (part.type.startsWith("tool-")) {
                      const toolPart = part as ToolPart;
                      const name =
                        toolPart.toolName ?? part.type.replace("tool-", "");
                      return (
                        <Tool key={`${message.id}-tool-${i}`}>
                          <ToolHeader
                            type={part.type as never}
                            state={toolPart.state as never}
                            toolName={name}
                            title={toolLabel(name, toolPart.output)}
                          />
                          {isTable(toolPart.output) && (
                            <div className="p-2">
                              <StoredTable
                                table={toolPart.output.table ?? name}
                                data={toolPart.output}
                                caption={toolLabel(name, toolPart.output)}
                              />
                            </div>
                          )}
                        </Tool>
                      );
                    }
                    return null;
                  })}
                </MessageContent>
              </Message>
            ))
          )}
          {error && (
            <Alert variant="destructive">
              <AlertTitle>The coach could not answer</AlertTitle>
              <AlertDescription>{error.message}</AlertDescription>
              <AlertAction>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => {
                    regenerate();
                    focusInput();
                  }}
                >
                  Try again
                </Button>
              </AlertAction>
            </Alert>
          )}
        </ConversationContent>
        <ConversationScrollButton
          aria-label="Scroll to latest message"
          onClick={focusInput}
        />
      </Conversation>
      <div className="w-full px-4 pb-4 sm:px-6 lg:px-8">
        <PromptInput onSubmit={(message) => send(message.text)}>
          <PromptInputTextarea
            ref={input}
            placeholder="Ask your coach..."
            aria-label="Message your coach"
            enterKeyHint="send"
            className="pr-12"
            onKeyDown={(event) => {
              if (busy && event.key === "Enter" && !event.shiftKey)
                event.preventDefault();
            }}
          />
          <PromptInputSubmit
            status={status}
            onStop={stop}
            className="absolute right-2 bottom-1"
          />
        </PromptInput>
      </div>
    </div>
  );
}
