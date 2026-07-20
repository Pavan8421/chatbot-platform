import { useEffect, useRef } from 'react'
import { useInfiniteQuery } from '@tanstack/react-query'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { FileText } from 'lucide-react'
import { listMessages } from '@/api/messages'
import { Button } from '@/components/ui/button'
import { cn } from '@/utils/cn'

function getErrorMessage(error) {
  const detail = error?.response?.data?.detail
  if (typeof detail === 'string') return detail
  return error?.message || 'Something went wrong'
}

const markdownComponents = {
  h1: ({ children }) => (
    <h1 className="mb-2 mt-3 text-base font-semibold first:mt-0">{children}</h1>
  ),
  h2: ({ children }) => (
    <h2 className="mb-2 mt-3 text-sm font-semibold first:mt-0">{children}</h2>
  ),
  h3: ({ children }) => (
    <h3 className="mb-1.5 mt-2.5 text-sm font-semibold first:mt-0">{children}</h3>
  ),
  h4: ({ children }) => (
    <h4 className="mb-1.5 mt-2 text-sm font-medium first:mt-0">{children}</h4>
  ),
  p: ({ children }) => <p className="mb-2 last:mb-0 whitespace-pre-wrap">{children}</p>,
  strong: ({ children }) => <strong className="font-semibold">{children}</strong>,
  em: ({ children }) => <em className="italic">{children}</em>,
  ul: ({ children }) => (
    <ul className="mb-2 list-disc space-y-1 pl-5 last:mb-0">{children}</ul>
  ),
  ol: ({ children }) => (
    <ol className="mb-2 list-decimal space-y-1 pl-5 last:mb-0">{children}</ol>
  ),
  li: ({ children }) => <li className="leading-relaxed">{children}</li>,
  a: ({ href, children }) => (
    <a
      href={href}
      target="_blank"
      rel="noreferrer"
      className="underline underline-offset-2"
    >
      {children}
    </a>
  ),
  code: ({ className, children }) => {
    const isBlock = Boolean(className)
    if (isBlock) {
      return (
        <code className="block overflow-x-auto rounded-md bg-black/10 px-3 py-2 font-mono text-xs">
          {children}
        </code>
      )
    }
    return (
      <code className="rounded bg-black/10 px-1 py-0.5 font-mono text-[0.85em]">
        {children}
      </code>
    )
  },
  pre: ({ children }) => <pre className="mb-2 overflow-x-auto last:mb-0">{children}</pre>,
  blockquote: ({ children }) => (
    <blockquote className="mb-2 border-l-2 border-current/30 pl-3 opacity-90 last:mb-0">
      {children}
    </blockquote>
  ),
  hr: () => <hr className="my-3 border-[var(--color-border)]" />,
  table: ({ children }) => (
    <div className="mb-2 overflow-x-auto last:mb-0">
      <table className="w-full border-collapse text-left text-xs">{children}</table>
    </div>
  ),
  th: ({ children }) => (
    <th className="border border-current/20 px-2 py-1 font-semibold">{children}</th>
  ),
  td: ({ children }) => (
    <td className="border border-current/20 px-2 py-1">{children}</td>
  ),
}

function MessageContent({ content }) {
  return (
    <div className="break-words [&_:first-child]:mt-0">
      <ReactMarkdown remarkPlugins={[remarkGfm]} components={markdownComponents}>
        {content}
      </ReactMarkdown>
    </div>
  )
}

function MessageBubble({ message }) {
  const isUser = message.role === 'user'
  const files = message.files ?? []

  return (
    <div
      className={cn('flex w-full', isUser ? 'justify-end' : 'justify-start')}
    >
      <div
        className={cn(
          'max-w-[85%] rounded-lg px-3.5 py-2.5 text-sm leading-relaxed',
          isUser
            ? 'bg-[var(--color-primary)] text-[var(--color-primary-foreground)]'
            : 'bg-[var(--color-muted)] text-[var(--color-foreground)]',
        )}
      >
        <p className="mb-1 text-[0.65rem] font-medium uppercase tracking-wide opacity-70">
          {isUser ? 'You' : 'Assistant'}
        </p>
        {files.length > 0 ? (
          <ul className="mb-2 flex flex-col gap-1">
            {files.map((file) => (
              <li
                key={file.id}
                className={cn(
                  'inline-flex max-w-full items-center gap-1.5 rounded-md px-2 py-1 text-xs',
                  isUser ? 'bg-black/15' : 'bg-[var(--color-card)] border border-[var(--color-border)]',
                )}
              >
                <FileText className="h-3.5 w-3.5 shrink-0 opacity-80" />
                <span className="truncate" title={file.filename}>
                  {file.filename}
                </span>
              </li>
            ))}
          </ul>
        ) : null}
        <MessageContent content={message.content} />
      </div>
    </div>
  )
}

export function MessageList({ conversationId, isSending = false }) {
  const scrollRef = useRef(null)

  const {
    data,
    isLoading,
    isError,
    error,
    hasNextPage,
    isFetchingNextPage,
    fetchNextPage,
  } = useInfiniteQuery({
    queryKey: ['conversations', conversationId, 'messages'],
    queryFn: ({ pageParam }) =>
      listMessages(conversationId, { cursor: pageParam, limit: 50 }),
    initialPageParam: undefined,
    getNextPageParam: (lastPage) =>
      lastPage.has_more ? lastPage.next_cursor : undefined,
    enabled: Boolean(conversationId),
  })

  const messages = data?.pages.flatMap((page) => page.items) ?? []

  useEffect(() => {
    const el = scrollRef.current
    if (!el) return
    el.scrollTop = el.scrollHeight
  }, [messages.length, isSending, conversationId])

  if (isLoading) {
    return (
      <div className="flex min-h-0 flex-1 items-center justify-center px-5 py-8">
        <p className="text-sm text-[var(--color-muted-foreground)]">Loading messages…</p>
      </div>
    )
  }

  if (isError) {
    return (
      <div className="flex min-h-0 flex-1 items-center justify-center px-5 py-8">
        <p className="text-sm text-[var(--color-destructive)]" role="alert">
          {getErrorMessage(error)}
        </p>
      </div>
    )
  }

  if (messages.length === 0 && !isSending) {
    return (
      <div className="flex min-h-0 flex-1 flex-col items-center justify-center gap-2 px-5 py-12 text-center">
        <p className="text-sm text-[var(--color-muted-foreground)]">
          No messages yet. Send a message to start the conversation.
        </p>
      </div>
    )
  }

  return (
    <div className="flex min-h-0 flex-1 flex-col overflow-hidden">
      <div
        ref={scrollRef}
        className="min-h-0 flex-1 space-y-3 overflow-y-auto overscroll-contain px-5 py-4"
      >
        {messages.map((message) => (
          <MessageBubble key={message.id} message={message} />
        ))}
        {isSending ? (
          <div className="flex justify-start">
            <div className="rounded-lg bg-[var(--color-muted)] px-3.5 py-2.5 text-sm text-[var(--color-muted-foreground)]">
              <p className="mb-1 text-[0.65rem] font-medium uppercase tracking-wide opacity-70">
                Assistant
              </p>
              Assistant is thinking…
            </div>
          </div>
        ) : null}
      </div>

      {hasNextPage ? (
        <div className="shrink-0 border-t border-[var(--color-border)] px-5 py-3">
          <Button
            type="button"
            variant="outline"
            size="sm"
            className="w-full"
            disabled={isFetchingNextPage}
            onClick={() => fetchNextPage()}
          >
            {isFetchingNextPage ? 'Loading…' : 'Load more messages'}
          </Button>
        </div>
      ) : null}
    </div>
  )
}
