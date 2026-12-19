import { useCallback, useEffect, useState } from 'react'
import { toast } from 'sonner'
import type { Conversation, User } from '@/api/types'
import { ApiError, errorMessage } from '@/api/client'
import { useActiveConversation } from '@/hooks/useActiveConversation'
import { hasChat } from '@/hooks/chatStore'
import { useLogout } from '@/queries/useAuth'
import { useConfig } from '@/queries/useConfig'
import { useConversation } from '@/queries/useConversation'
import { useConversationMessages } from '@/queries/useConversationMessages'
import {
  useConversations,
  useCreateConversation,
  useDeleteConversation,
  useUpdateConversationModel,
} from '@/queries/useConversations'
import { useFiles, useUploadFile } from '@/queries/useFiles'
import { useRunState } from '@/queries/useRunState'
import { ChatView } from '@/components/chat/ChatView'
import { WorkspacePanel } from '@/components/workspace/WorkspacePanel'
import { ConfirmDialog } from '@/components/ui/ConfirmDialog'
import { ErrorState } from '@/components/ui/ErrorState'
import { Spinner } from '@/components/ui/Spinner'
import { Sidebar } from './Sidebar'
import { TopBar } from './TopBar'
import { AccountPanel, type PanelKind } from './AccountPanels'

export function AppShell({
  user,
  theme,
  onToggleTheme,
}: {
  user: User
  theme: 'light' | 'dark'
  onToggleTheme: () => void
}) {
  const [sidebarOpen, setSidebarOpen] = useState(true)
  // 右侧工作区默认收起，用户可从顶栏展开，或点击文件/产物时自动展开
  const [workspaceOpen, setWorkspaceOpen] = useState(false)
  const [selectedFileId, setSelectedFileId] = useState<string | null>(null)
  const [pendingDelete, setPendingDelete] = useState<Conversation | null>(null)
  const [panel, setPanel] = useState<PanelKind | null>(null)
  const [pendingModel, setPendingModel] = useState<{ conversationId: string; model: string } | null>(
    null,
  )

  const configQuery = useConfig()
  const conversationsQuery = useConversations()
  const conversations = conversationsQuery.data ?? []
  const { activeId, setActiveId } = useActiveConversation(conversations)

  const detailQuery = useConversation(activeId)
  const messagesQuery = useConversationMessages(activeId)
  const filesQuery = useFiles(activeId)
  const runStateQuery = useRunState(activeId ?? '')

  const { mutate: createConversation, isPending: creating } = useCreateConversation()
  const { mutate: deleteConversation } = useDeleteConversation()
  const { mutate: updateModel, isPending: updatingModel } = useUpdateConversationModel()
  const { mutate: uploadFile, isPending: uploading } = useUploadFile()
  const { mutate: logout, isPending: loggingOut } = useLogout()

  const booting = configQuery.isPending || conversationsQuery.isPending
  const bootError = configQuery.error ?? conversationsQuery.error

  useEffect(() => {
    setSelectedFileId(null)
  }, [activeId])

  useEffect(() => {
    if (messagesQuery.isError) toast.error(errorMessage(messagesQuery.error, '加载会话失败'))
  }, [messagesQuery.isError, messagesQuery.error])

  const handleNew = () => {
    if (creating) return
    createConversation(undefined, {
      onSuccess: (created) => setActiveId(created.id),
      onError: (e) => toast.error(errorMessage(e, '新建会话失败')),
    })
  }

  const confirmDelete = () => {
    const conversation = pendingDelete
    if (!conversation) return
    setPendingDelete(null)
    deleteConversation(conversation.id, {
      onSuccess: () => toast.success('会话已删除'),
      onError: (e) => toast.error(errorMessage(e, '删除会话失败')),
    })
  }

  const handleUpload = useCallback(
    (file: File) => {
      if (!activeId) return
      uploadFile(
        { conversationId: activeId, file },
        {
          onSuccess: (row) => toast.success(`已上传 ${row.filename}，已放到 inputs/`),
          onError: (e) => toast.error(e instanceof ApiError ? e.message : '上传失败'),
        },
      )
    },
    [activeId, uploadFile],
  )

  const handleOpenFile = useCallback((fileId: string) => {
    setSelectedFileId(fileId)
    setWorkspaceOpen(true)
  }, [])

  if (booting) {
    return (
      <div className="flex h-full items-center justify-center gap-2 text-[13px] text-text-3">
        <Spinner />
        正在准备…
      </div>
    )
  }

  if (bootError) {
    return (
      <div className="h-full bg-bg text-text">
        <ErrorState
          title="启动失败"
          message={errorMessage(bootError, '启动失败')}
          onRetry={() => {
            void configQuery.refetch()
            void conversationsQuery.refetch()
          }}
        />
      </div>
    )
  }

  const detail = detailQuery.data
  const messages = messagesQuery.data ?? (messagesQuery.isError ? [] : null)
  // 切回一个对话状态还在内存里的会话时，不必等消息接口返回，直接用本地对话状态渲染
  const storedChat = activeId ? hasChat(activeId) : false
  const files = filesQuery.data ?? []
  const currentModel =
    detail && pendingModel?.conversationId === detail.id ? pendingModel.model : detail?.model

  return (
    <div className="flex h-full min-h-0 bg-bg text-text">
      {sidebarOpen && (
        <Sidebar
          conversations={conversations}
          activeId={activeId}
          creating={creating}
          user={user}
          loggingOut={loggingOut}
          onSelect={setActiveId}
          onNew={handleNew}
          onDelete={setPendingDelete}
          onCollapse={() => setSidebarOpen(false)}
          onOpenPanel={setPanel}
          onLogout={() =>
            logout(undefined, {
              onSuccess: () => toast.success('已退出登录'),
              onError: (e) => toast.error(errorMessage(e, '退出登录失败')),
            })
          }
        />
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        {detail ? (
          <TopBar
            conversation={detail}
            theme={theme}
            onToggleTheme={onToggleTheme}
            sidebarOpen={sidebarOpen}
            runState={runStateQuery.data}
            workspaceOpen={workspaceOpen}
            onOpenSidebar={() => setSidebarOpen(true)}
            onToggleWorkspace={() => setWorkspaceOpen((v) => !v)}
            onOpenConversation={setActiveId}
          />
        ) : (
          <div className="h-12 shrink-0 border-b border-border" />
        )}

        <div className="flex min-h-0 flex-1">
          <main className="min-w-0 flex-1">
            {detail && (messages !== null || storedChat) ? (
              <ChatView
                key={detail.id}
                conversation={detail}
                files={files}
                initialMessages={messages ?? []}
                models={configQuery.data?.models ?? [detail.model]}
                model={currentModel ?? detail.model}
                modelUpdating={updatingModel}
                runState={runStateQuery.data}
                onChangeModel={(model) => {
                  if (model === detail.model || updatingModel) return
                  setPendingModel({ conversationId: detail.id, model })
                  updateModel(
                    { id: detail.id, model },
                    {
                      onSuccess: () => {
                        setPendingModel(null)
                        toast.success('已切换模型，下一条消息生效')
                      },
                      onError: (e) => {
                        setPendingModel(null)
                        toast.error(errorMessage(e, '切换模型失败'))
                      },
                    },
                  )
                }}
                uploading={uploading}
                onUpload={handleUpload}
                onOpenFile={handleOpenFile}
              />
            ) : detailQuery.isError ? (
              <ErrorState
                title="会话加载失败"
                message={errorMessage(detailQuery.error, '加载会话失败')}
                onRetry={() => {
                  void detailQuery.refetch()
                  void messagesQuery.refetch()
                  void filesQuery.refetch()
                }}
              />
            ) : (
              <div className="flex h-full items-center justify-center gap-2 text-[13px] text-text-3">
                <Spinner />
                加载会话…
              </div>
            )}
          </main>

          {workspaceOpen && detail && (
            <WorkspacePanel
              key={detail.id}
              conversationId={detail.id}
              files={files}
              selectedFileId={selectedFileId}
              onSelectFile={setSelectedFileId}
            />
          )}
        </div>
      </div>

      {panel && (
        <AccountPanel
          kind={panel}
          user={user}
          onClose={() => setPanel(null)}
          onOpenConversation={(id) => {
            setActiveId(id)
            void conversationsQuery.refetch()
          }}
        />
      )}

      <ConfirmDialog
        open={pendingDelete !== null}
        title="删除这个会话？"
        description={
          pendingDelete
            ? `「${pendingDelete.title}」的聊天记录、产物和工作区文件都会被删除，无法恢复。`
            : ''
        }
        onConfirm={confirmDelete}
        onCancel={() => setPendingDelete(null)}
      />
    </div>
  )
}
