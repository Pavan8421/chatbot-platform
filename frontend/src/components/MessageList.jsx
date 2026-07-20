import { useEffect, useRef } from 'react'
import { useInfiniteQuery } from '@tanstack/react-query'
import { listMessages } from '@/api/messages'
import { Button } from '@/components/ui/button'
import { cn } from '@/utils/cn'

function getErrorMessage(error) {
  const detail = error?.response?.data?.detail
  if (typeof detail === 'string') return detail
  return error?.message || 'Something went wrong'
}

function MessageBubble({ message }) {
  const isUser = message.role === 'user'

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
        <p className="whitespace-pre-wrap break-words">{message.content}</p>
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
