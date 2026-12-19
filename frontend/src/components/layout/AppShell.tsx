import { lazy, Suspense, useCallback, useEffect, useState } from 'react'
import { toast } from 'sonner'
import type { Conversation, FileItem, User } from '@/api/types'
import { ApiError, errorMessage } from '@/api/client'
import { cn } from '@/lib/utils'
import { useActiveConversation } from '@/hooks/useActiveConversation'
import { useIsDesktop } from '@/hooks/useMediaQuery'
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
import { useDeleteFile, useFiles, useUploadFile } from '@/queries/useFiles'
import { useRunState } from '@/queries/useRunState'
import { ConfirmDialog } from '@/components/ui/ConfirmDialog'
import { Drawer } from '@/components/ui/Drawer'
import { ErrorState } from '@/components/ui/ErrorState'
import { Spinner } from '@/components/ui/Spinner'
import { Sidebar } from './Sidebar'
import { TopBar } from './TopBar'
import type { PanelKind } from './AccountPanels'
import { CommandPalette } from './CommandPalette'

const ChatView = lazy(() => import('@/components/chat/ChatView').then((module) => ({ default: module.ChatView })))
const WorkspacePanel = lazy(() =>
  import('@/components/workspace/WorkspacePanel').then((module) => ({ default: module.WorkspacePanel })),
)
const AccountPanel = lazy(() => import('./AccountPanels').then((module) => ({ default: module.AccountPanel })))

export function AppShell({
  user,
  theme,
  onToggleTheme,
}: {
  user: User
  theme: 'light' | 'dark'
  onToggleTheme: () => void
}) {
  const isDesktop = useIsDesktop()
  const [sidebarOpen, setSidebarOpen] = useState(true)
  // 移动端/平板：侧栏为左侧抽屉，默认收起
  const [sidebarDrawerOpen, setSidebarDrawerOpen] = useState(false)
  // 右侧工作区默认收起，用户可从顶栏展开，或点击文件/产物时自动展开；非桌面端以抽屉/全屏面板呈现
  const [workspaceOpen, setWorkspaceOpen] = useState(false)
  const [selectedFileId, setSelectedFileId] = useState<string | null>(null)
  const [pendingDelete, setPendingDelete] = useState<Conversation | null>(null)
  const [panel, setPanel] = useState<PanelKind | null>(null)
  const [commandOpen, setCommandOpen] = useState(false)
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
  const { mutate: deleteFile } = useDeleteFile()
  const { mutate: logout, isPending: loggingOut } = useLogout()

  const booting = configQuery.isPending || conversationsQuery.isPending
  const bootError = configQuery.error ?? conversationsQuery.error

  useEffect(() => {
    setSelectedFileId(null)
    if (!isDesktop) {
      setWorkspaceOpen(false)
      setSidebarDrawerOpen(false)
    }
  }, [activeId, isDesktop])

  useEffect(() => {
    if (!isDesktop || !activeId) return
    const firstOutput = filesQuery.data?.find((file) => file.kind === 'output')
    if (!firstOutput) return
    setWorkspaceOpen(true)
    setSelectedFileId((current) => current ?? firstOutput.id)
  }, [activeId, filesQuery.data, isDesktop])

  useEffect(() => {
    const handleShortcut = (event: KeyboardEvent) => {
      if (pendingDelete || panel) return
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault()
        setCommandOpen(true)
      }
    }
    window.addEventListener('keydown', handleShortcut)
    return () => window.removeEventListener('keydown', handleShortcut)
  }, [pendingDelete, panel])

  useEffect(() => {
    if (messagesQuery.isError) toast.error(errorMessage(messagesQuery.error, '加载会话失败'))
  }, [messagesQuery.isError, messagesQuery.error])

  const handleSelect = (id: string) => {
    setActiveId(id)
    setSidebarDrawerOpen(false)
  }

  const handleNew = () => {
    if (creating) return
    createConversation(undefined, {
      onSuccess: (created) => {
        setActiveId(created.id)
        setSidebarDrawerOpen(false)
      },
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

  const handleRemoveFile = useCallback(
    (file: FileItem) => {
      if (!activeId) return
      deleteFile(
        { fileId: file.id, conversationId: activeId },
        {
          onSuccess: () => {
            setSelectedFileId((prev) => (prev === file.id ? null : prev))
            toast.success(`已移除 ${file.filename}`)
          },
          onError: (e) => toast.error(errorMessage(e, '移除文件失败')),
        },
      )
    },
    [activeId, deleteFile],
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

  const sidebarProps = {
    conversations,
    activeId,
    creating,
    user,
    loggingOut,
    onSelect: handleSelect,
    onNew: handleNew,
    onDelete: setPendingDelete,
    onOpenPanel: (kind: PanelKind) => {
      setSidebarDrawerOpen(false)
      setPanel(kind)
    },
    onOpenCommand: () => {
      setSidebarDrawerOpen(false)
      setCommandOpen(true)
    },
    onLogout: () =>
      logout(undefined, {
        onSuccess: () => toast.success('已退出登录'),
        onError: (e) => toast.error(errorMessage(e, '退出登录失败')),
      }),
  }
  const showSidebarInline = isDesktop && sidebarOpen

  return (
    <div className="relative flex h-dvh min-h-0 w-full overflow-hidden bg-bg text-text">
      <a href="#main-content" className="wb-skip-link">
        跳到主要内容
      </a>
      {isDesktop && (
        // 桌面内联侧栏：常驻挂载，靠宽度折叠 + 内容位移淡出做开合动画；内容宽度固定，避免折叠时文字重排
        <div
          className={cn(
            'shrink-0 overflow-hidden transition-[width] duration-[220ms] ease-[cubic-bezier(0.2,0,0,1)]',
            sidebarOpen ? 'w-[260px]' : 'w-0',
          )}
          aria-hidden={!sidebarOpen}
          inert={!sidebarOpen}
        >
          <div
            className={cn(
              'h-full w-[260px] transition-[opacity,transform] duration-[220ms] ease-[cubic-bezier(0.2,0,0,1)]',
              sidebarOpen ? 'translate-x-0 opacity-100' : '-translate-x-3 opacity-0',
            )}
          >
            <Sidebar {...sidebarProps} onCollapse={() => setSidebarOpen(false)} />
          </div>
        </div>
      )}
      {!isDesktop && (
        <Drawer
          open={sidebarDrawerOpen}
          onClose={() => setSidebarDrawerOpen(false)}
          side="left"
          label="会话列表"
        >
          <Sidebar {...sidebarProps} embedded onCollapse={() => setSidebarDrawerOpen(false)} />
        </Drawer>
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        {detail ? (
          <TopBar
            conversation={detail}
            theme={theme}
            onToggleTheme={onToggleTheme}
            sidebarOpen={showSidebarInline}
            runState={runStateQuery.data}
            workspaceOpen={workspaceOpen}
            onOpenSidebar={() =>
              isDesktop ? setSidebarOpen(true) : setSidebarDrawerOpen(true)
            }
            onToggleWorkspace={() => setWorkspaceOpen((v) => !v)}
            onOpenConversation={handleSelect}
          />
        ) : (
          <div className="h-12 shrink-0 border-b border-border" />
        )}

        <div className="flex min-h-0 flex-1">
          <main id="main-content" className="min-h-0 min-w-0 flex-1" tabIndex={-1}>
            {detail && (messages !== null || storedChat) ? (
              <Suspense
                fallback={
                  <div className="flex h-full items-center justify-center gap-2 text-[13px] text-text-3">
                    <Spinner />
                    正在打开会话…
                  </div>
                }
              >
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
                  onRemoveFile={handleRemoveFile}
                  onOpenFile={handleOpenFile}
                />
              </Suspense>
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

          {isDesktop && detail && (
            // 桌面工作区：与侧栏对称的宽度折叠动画
            <div
              className={cn(
                'shrink-0 overflow-hidden transition-[width] duration-[220ms] ease-[cubic-bezier(0.2,0,0,1)]',
                workspaceOpen ? 'w-[380px]' : 'w-0',
              )}
              aria-hidden={!workspaceOpen}
              inert={!workspaceOpen}
            >
              <div
                className={cn(
                  'h-full w-[380px] transition-[opacity,transform] duration-[220ms] ease-[cubic-bezier(0.2,0,0,1)]',
                  workspaceOpen ? 'translate-x-0 opacity-100' : 'translate-x-3 opacity-0',
                )}
              >
                {workspaceOpen && (
                  <Suspense
                    fallback={
                      <div className="flex h-full items-center justify-center gap-2 text-[13px] text-text-3">
                        <Spinner />
                        正在打开工作区…
                      </div>
                    }
                  >
                    <WorkspacePanel
                      key={detail.id}
                      conversationId={detail.id}
                      files={files}
                      selectedFileId={selectedFileId}
                      onSelectFile={setSelectedFileId}
                    />
                  </Suspense>
                )}
              </div>
            </div>
          )}
          {!isDesktop && detail && (
            <Drawer
              open={workspaceOpen}
              onClose={() => setWorkspaceOpen(false)}
              side="right"
              label="工作区文件与产物"
            >
              <Suspense
                fallback={
                  <div className="flex h-full items-center justify-center gap-2 text-[13px] text-text-3">
                    <Spinner />
                    正在打开工作区…
                  </div>
                }
              >
                <WorkspacePanel
                  key={detail.id}
                  conversationId={detail.id}
                  files={files}
                  selectedFileId={selectedFileId}
                  onSelectFile={setSelectedFileId}
                  onClose={() => setWorkspaceOpen(false)}
                  embedded
                />
              </Suspense>
            </Drawer>
          )}
        </div>
      </div>

      {panel && (
        <Suspense
          fallback={
            <div className="fixed inset-0 z-40 flex items-center justify-center bg-black/20">
              <div className="rounded-lg border border-border bg-bg px-4 py-3 text-[13px] text-text-2">
                正在打开面板…
              </div>
            </div>
          }
        >
          <AccountPanel
            kind={panel}
            user={user}
            onClose={() => setPanel(null)}
            onOpenConversation={(id) => {
              setActiveId(id)
              void conversationsQuery.refetch()
            }}
          />
        </Suspense>
      )}

      <ConfirmDialog
        open={pendingDelete !== null}
        title="删除这个会话？"
        description={
          pendingDelete
            ? pendingDelete.project_id
              ? `将永久删除「${pendingDelete.title}」的聊天记录。项目共享文件和账号记忆会保留。你可以在「记忆」中单独删除记忆。`
              : `将永久删除「${pendingDelete.title}」的聊天记录、输入文件和产物。账号记忆会保留，可在「记忆」中单独删除。`
            : ''
        }
        onConfirm={confirmDelete}
        onCancel={() => setPendingDelete(null)}
      />

      <CommandPalette
        open={commandOpen}
        conversations={conversations}
        workspaceOpen={workspaceOpen}
        theme={theme}
        onClose={() => setCommandOpen(false)}
        onNew={handleNew}
        onSelectConversation={handleSelect}
        onToggleWorkspace={() => setWorkspaceOpen((value) => !value)}
        onToggleTheme={onToggleTheme}
      />
    </div>
  )
}
