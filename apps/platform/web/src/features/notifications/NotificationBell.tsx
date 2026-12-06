import { Badge, Button, EmptyState, Panel, Spinner, Stack, Text } from "@hif/web/ui";
import { useState } from "react";

import {
  type Notice,
  useMarkAllRead,
  useMarkRead,
  useNotices,
  useProfileSync,
  useUnreadCount,
} from "./data";
import { appHref, badgeText } from "./link";

/**
 * The bell in the top bar, with the unread count; it opens the inbox. Shown only when signed in.
 * `home`: the reader's role screen, where an older notice's case link opens.
 */
export function NotificationBell({ home }: { home: string }) {
  useProfileSync();
  const unread = useUnreadCount();
  const [open, setOpen] = useState(false);
  const text = badgeText(unread.data ?? 0);
  return (
    <>
      <Button
        size="sm"
        variant="ghost"
        aria-label={text === null ? "Notificaciones" : `Notificaciones, ${text} sin leer`}
        aria-expanded={open}
        onClick={() => {
          setOpen((o) => !o);
        }}
        trailing={text !== null && <Badge tone="danger">{text}</Badge>}
      >
        <span aria-hidden="true">🔔</span>
      </Button>
      {open && (
        <Inbox
          home={home}
          onClose={() => {
            setOpen(false);
          }}
        />
      )}
    </>
  );
}

export function Inbox({ home, onClose }: { home: string; onClose: () => void }) {
  const notices = useNotices(true);
  const markRead = useMarkRead();
  const markAll = useMarkAllRead();
  const openNotice = async (n: Notice) => {
    if (n.read_at === null) await markRead.mutateAsync(n.id).catch(() => undefined);
    window.location.assign(appHref(n.action_url, home));
  };
  const list = notices.data ?? [];
  return (
    <Panel
      title="Notificaciones"
      onClose={onClose}
      footer={
        list.some((n) => n.read_at === null) && (
          <Button
            size="sm"
            variant="secondary"
            loading={markAll.isPending}
            onClick={() => {
              markAll.mutate();
            }}
          >
            Marcar todo como leído
          </Button>
        )
      }
    >
      {notices.isPending ? (
        <Spinner />
      ) : list.length === 0 ? (
        <EmptyState title="No tienes notificaciones" />
      ) : (
        <ul className="hif-inbox" aria-label="Notificaciones">
          {list.map((n) => (
            <li key={n.id} data-kind={n.kind} data-unread={n.read_at === null}>
              <button type="button" className="hif-inbox__item" onClick={() => void openNotice(n)}>
                <Stack gap={1}>
                  {n.kind === "action_required" && (
                    <Badge tone="warning" dot={n.read_at === null ? "pulse" : true}>
                      Requiere tu acción
                    </Badge>
                  )}
                  <Text>{n.read_at === null ? <strong>{n.title}</strong> : n.title}</Text>
                  <Text tone="muted">{n.body.split("\n")[0]}</Text>
                </Stack>
              </button>
            </li>
          ))}
        </ul>
      )}
    </Panel>
  );
}
