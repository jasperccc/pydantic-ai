import { Component, type ErrorInfo, type ReactNode } from 'react'
import { ErrorState } from './ErrorState'

export class ErrorBoundary extends Component<{ children: ReactNode }, { error: Error | null }> {
  state: { error: Error | null } = { error: null }

  static getDerivedStateFromError(error: Error) {
    return { error }
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error('界面渲染出错', error, info)
  }

  render() {
    if (this.state.error) {
      return (
        <div className="flex h-full items-center justify-center bg-bg text-text">
          <ErrorState
            title="页面出错了"
            message={this.state.error.message || '发生了未知错误，请刷新页面重试'}
            onRetry={() => location.reload()}
            retryLabel="刷新页面"
          />
        </div>
      )
    }
    return this.props.children
  }
}
