"use client";

import { useChat } from "@ai-sdk/react";
import {
  Conversation,
  ConversationContent,
  ConversationEmptyState,
  ConversationScrollButton,
} from "@/components/ai-elements/conversation";
import { Message, MessageContent, MessageResponse } from "@/components/ai-elements/message";
import {
  PromptInput,
  PromptInputTextarea,
  PromptInputSubmit,
} from "@/components/ai-elements/prompt-input";
import { Tool, ToolHeader, ToolContent } from "@/components/ai-elements/tool";
import { MessageSquare } from "lucide-react";

export function Coach() {
  const { messages, sendMessage, status } = useChat();

  return (
    <div className="flex h-[calc(100vh-4rem)] flex-col">
      <Conversation className="flex-1">
        <ConversationContent>
          {messages.length === 0 ? (
            <ConversationEmptyState
              icon={<MessageSquare className="size-12" />}
              title="Coach"
              description="Ask about your last games, your drill, or what to work on."
            />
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
                      const toolPart = part as {
                        state: string;
                        output?: unknown;
                        toolName?: string;
                      };
                      const matches =
                        Array.isArray(toolPart.output)
                          ? toolPart.output.length
                          : null;
                      return (
                        <Tool key={`${message.id}-tool-${i}`}>
                          <ToolHeader
                            type={part.type as never}
                            state={toolPart.state as never}
                            toolName={
                              toolPart.toolName ??
                              part.type.replace("tool-", "")
                            }
                          />
                          <ToolContent>
                            {matches !== null
                              ? `read ${matches} matches`
                              : null}
                          </ToolContent>
                        </Tool>
                      );
                    }
                    return null;
                  })}
                </MessageContent>
              </Message>
            ))
          )}
          <ConversationScrollButton />
        </ConversationContent>
      </Conversation>
      <PromptInput
        onSubmit={(message) => {
          sendMessage({ text: message.text });
        }}
        className="max-w-2xl pb-4"
      >
        <PromptInputTextarea
          placeholder="Ask your coach..."
          className="pr-12"
        />
        <PromptInputSubmit
          status={status === "streaming" ? "streaming" : "ready"}
          className="absolute right-2 bottom-1"
        />
      </PromptInput>
    </div>
  );
}
