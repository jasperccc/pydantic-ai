export const queryKeys = {
  me: ['me'] as const,
  config: ['config'] as const,
  conversations: ['conversations'] as const,
  conversation: (id: string) => ['conversation', id] as const,
  messages: (id: string) => ['messages', id] as const,
  files: (id: string) => ['files', id] as const,
  fileText: (fileId: string) => ['fileText', fileId] as const,
  approvals: (id: string) => ['approvals', id] as const,
}
