import { useCallback, useEffect, useRef, useState } from 'react'
import { Toaster, toast } from 'sonner'
import type { UIMessage } from 'ai'
import { Loader2 } from 'lucide-react'
import { api, ApiError } from './lib/api'
import type { AppConfig, Conversation, FileItem } from './lib/types'
import { Sidebar } from './components/Sidebar'
import { TopBar } from './components/TopBar'
import { ChatView } from './components/ChatView'
import { WorkspacePanel } from './components/WorkspacePanel'
import { ConfirmDialog } from './components/ConfirmDialog'

export default function App() {
  const [config, setConfig] = useState<AppConfig | null>(null)
  const [conversations, setConversations] = useState<Conversation[]>([])
  const [activeId, setActiveId] = useState<string | null>(null)
  const [detail, setDetail] = useState<Conversation | null>(null)
  const [messages, setMessages] = useState<UIMessage[] | null>(null)
  const [files, setFiles] = useState<FileItem[]>([])
  const [booting, setBooting] = useState(true)
  const [bootError, setBootError] = useState<string | null>(null)
  const [sidebarOpen, setSidebarOpen] = useState(true)
  const [workspaceOpen, setWorkspaceOpen] = useState(true)
  const [selectedFileId, setSelectedFileId] = useState<string | null>(null)
  const [creating, setCreating] = useState(false)
  const [uploading, setUploading] = useState(false)
  const [pendingDelete, setPendingDelete] = useState<Conversation | null>(null)

  const activeIdRef = useRef<string | null>(null)
  activeIdRef.current = activeId

  useEffect(() => {
    let alive = true
    ;(async () => {
      try {
        const [cfg, list] = await Promise.all([api.getConfig(), api.listConversations()])
        if (!alive) return
        setConfig(cfg)
        let items = list
        if (items.length === 0) {
          const c = await api.createConversation()
          items = [c]
        }
        if (!alive) return
        setConversations(items)
        setActiveId((prev) => prev ?? items[0].id)
      } catch (e) {
        if (alive) setBootError(e instanceof Error ? e.message : '启动失败')
      } finally {
        if (alive) setBooting(false)
      }
    })()
    return () => {
      alive = false
    }
  }, [])

  useEffect(() => {
    if (!activeId) return
    let alive = true
    setDetail(null)
    setMessages(null)
    setFiles([])
    setSelectedFileId(null)
    ;(async () => {
      try {
        const [d, msgs, fs] = await Promise.all([
          api.getConversation(activeId),
          api.getMessages(activeId),
          api.listFiles(activeId),
        ])
        if (!alive) return
        setDetail(d)
        setMessages(msgs as UIMessage[])
        setFiles(fs)
      } catch (e) {
        if (!alive) return
        toast.error(e instanceof Error ? e.message : '加载会话失败')
        setMessages([])
      }
    })()
    return () => {
      alive = false
    }
  }, [activeId])

  const refreshAfterRun = useCallback(async () => {
    const id = activeIdRef.current
    if (!id) return
    try {
      const [list, d, fs] = await Promise.all([api.listConversations(), api.getConversation(id), api.listFiles(id)])
      setConversations(list)
      if (activeIdRef.current === id) {
        setDetail(d)
        setFiles(fs)
      }
    } catch {
      /* 刷新失败不打扰用户，下次操作会再刷 */
    }
  }, [])

  const refreshFiles = useCallback(async () => {
    const id = activeIdRef.current
    if (!id) return
    try {
      const fs = await api.listFiles(id)
      if (activeIdRef.current === id) setFiles(fs)
    } catch {
      /* ignore */
    }
  }, [])

  const handleNew = async () => {
    if (creating) return
    setCreating(true)
    try {
      const c = await api.createConversation()
      setConversations((prev) => [c, ...prev])
      setActiveId(c.id)
    } catch (e) {
      toast.error(e instanceof Error ? e.message : '新建会话失败')
    } finally {
      setCreating(false)
    }
  }

  const confirmDelete = async () => {
    const conv = pendingDelete
    if (!conv) return
    setPendingDelete(null)
    try {
      await api.deleteConversation(conv.id)
      const rest = conversations.filter((c) => c.id !== conv.id)
      setConversations(rest)
      if (conv.id === activeIdRef.current) {
        if (rest.length > 0) {
          setActiveId(rest[0].id)
        } else {
          const c = await api.createConversation()
          setConversations([c])
          setActiveId(c.id)
        }
      }
      toast.success('会话已删除')
    } catch (e) {
      toast.error(e instanceof Error ? e.message : '删除会话失败')
    }
  }

  const handleUpload = useCallback(
    async (file: File) => {
      const id = activeIdRef.current
      if (!id) return
      setUploading(true)
      try {
        const row = await api.uploadFile(id, file)
        toast.success(`已上传 ${row.filename}，已放到 inputs/`)
        await refreshFiles()
      } catch (e) {
        toast.error(e instanceof ApiError ? e.message : '上传失败')
      } finally {
        setUploading(false)
      }
    },
    [refreshFiles],
  )

  if (booting) {
    return (
      <div className="flex h-full items-center justify-center gap-2 text-[13px] text-text-3">
        <Loader2 size={14} className="animate-spin" />
        正在准备…
      </div>
    )
  }

  if (bootError) {
    return (
      <div className="flex h-full flex-col items-center justify-center gap-2 px-6 text-center">
        <div className="text-[14px] font-medium">启动失败</div>
        <div className="max-w-[420px] text-[13px] text-text-2">{bootError}</div>
        <button
          type="button"
          onClick={() => location.reload()}
          className="mt-2 h-8 rounded-lg border border-border px-3 text-[13px] transition-colors duration-150 hover:bg-surface-2"
        >
          重试
        </button>
      </div>
    )
  }

  return (
    <div className="flex h-full min-h-0 bg-bg text-text">
      <Toaster position="top-center" toastOptions={{ style: { fontSize: '13px' } }} />

      {sidebarOpen && (
        <Sidebar
          conversations={conversations}
          activeId={activeId}
          creating={creating}
          onSelect={setActiveId}
          onNew={handleNew}
          onDelete={setPendingDelete}
          onCollapse={() => setSidebarOpen(false)}
        />
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        {detail ? (
          <TopBar
            conversation={detail}
            sidebarOpen={sidebarOpen}
            workspaceOpen={workspaceOpen}
            onOpenSidebar={() => setSidebarOpen(true)}
            onToggleWorkspace={() => setWorkspaceOpen((v) => !v)}
          />
        ) : (
          <div className="h-12 shrink-0 border-b border-border" />
        )}

        <div className="flex min-h-0 flex-1">
          <main className="min-w-0 flex-1">
            {detail && messages !== null ? (
              <ChatView
                key={detail.id}
                conversation={detail}
                config={config}
                files={files}
                initialMessages={messages}
                onChanged={refreshAfterRun}
                onFilesChanged={refreshFiles}
                onOpenFile={(fid) => {
                  setSelectedFileId(fid)
                  setWorkspaceOpen(true)
                }}
                uploading={uploading}
                onUpload={handleUpload}
              />
            ) : (
              <div className="flex h-full items-center justify-center gap-2 text-[13px] text-text-3">
                <Loader2 size={14} className="animate-spin" />
                加载会话…
              </div>
            )}
          </main>

          {workspaceOpen && detail && (
            <WorkspacePanel
              conversationId={detail.id}
              files={files}
              selectedFileId={selectedFileId}
              onSelectFile={setSelectedFileId}
            />
          )}
        </div>
      </div>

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
