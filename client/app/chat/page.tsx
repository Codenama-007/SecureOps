import type { Metadata } from "next";
import { ChatShell } from "@/components/chat/chat-shell";

export const metadata: Metadata = {
  title: "Chat",
  description: "SecureOps vulnerability scanning and investigation workspace.",
  robots: {
    index: false,
    follow: false,
  },
};

export default function ChatPage() {
  return <ChatShell />;
}
