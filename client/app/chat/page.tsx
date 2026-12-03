import type { Metadata } from "next";
import { ChatShell } from "@/components/chat/chat-shell";

export const metadata: Metadata = {
  title: "Chat",
  description:
    "A frontend-only SecureOps investigation workspace. The assistant, agent runtime, and scanning are not connected.",
};

export default function ChatPage() {
  return <ChatShell />;
}
