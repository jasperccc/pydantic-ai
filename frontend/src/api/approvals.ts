import { request } from './client'
import type { PendingApproval } from './types'

export const approvalsApi = {
  list: (conversationId: string) =>
    request<PendingApproval[]>(`/api/conversations/${conversationId}/approvals`),

  remember: (conversationId: string, toolCallId: string) =>
    request<void>(
      `/api/conversations/${conversationId}/approvals/${encodeURIComponent(toolCallId)}/remember`,
      { method: 'POST' },
    ),
}
