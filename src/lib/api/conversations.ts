/**
 * Conversations (Inbox) API Client  Sandesh AI
 * Typed functions for unified inbox, messages, and AI replies.
 */

import { apiRequest } from './client';

// -- Types ------------------------------------------------------

export interface Message {
  id: string;
  conversation_id: string;
  sender: string; // 'user' | 'lead'
  subject: string | null;
  content: string;
  created_at: string;
}

export interface Conversation {
  id: string;
  workspace_id: string;
  lead_id: string;
  lead_name: string | null;
  lead_email: string | null;
  lead_company: string | null;
  category: string; // INTERESTED | QUESTIONS | MEETING | NOT_INTERESTED | UNSUBSCRIBE | OUT_OF_OFFICE | UNCATEGORIZED
  confidence: number;
  ai_suggested_reply: string | null;
  last_message_at: string;
  created_at: string;
  messages: Message[];
}

export interface MessageCreatePayload {
  sender?: string;
  subject?: string;
  content: string;
}

export interface AIReplyResponse {
  suggested_reply: string;
  model_used: string;
}

// -- API Functions ----------------------------------------------

export async function getConversations(
  workspaceId: string,
  params?: { category?: string }
): Promise<Conversation[]> {
  const qs = new URLSearchParams({ workspace_id: workspaceId });
  if (params?.category) qs.set('category', params.category);
  return apiRequest<Conversation[]>(`/conversations?${qs.toString()}`);
}

export async function getConversation(id: string): Promise<Conversation> {
  return apiRequest<Conversation>(`/conversations/${id}`);
}

export async function sendMessage(
  conversationId: string,
  payload: MessageCreatePayload
): Promise<Message> {
  return apiRequest<Message>(`/conversations/${conversationId}/messages`, {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function updateCategory(
  conversationId: string,
  category: string
): Promise<{ message: string }> {
  return apiRequest<{ message: string }>(`/conversations/${conversationId}/category`, {
    method: 'PATCH',
    body: JSON.stringify({ category }),
  });
}

export async function generateAIReply(
  conversationId: string,
  context?: string
): Promise<AIReplyResponse> {
  return apiRequest<AIReplyResponse>(`/conversations/${conversationId}/ai-reply`, {
    method: 'POST',
    body: JSON.stringify({ context: context || null }),
  });
}
