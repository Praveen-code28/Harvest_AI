import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { DemoTag, EmptyState, ErrorBanner, PageHeader, Spinner, StatusBadge } from "../components/ui";
import { errorMessage } from "../lib/api";
import { formatDateTime } from "../lib/format";
import { listNotifications, markAllNotificationsRead, markNotificationRead, type AppNotification } from "../lib/notifications";
import type { Paginated } from "../types";

export default function NotificationsPage() {
  const navigate = useNavigate();
  const [data, setData] = useState<Paginated<AppNotification> | null>(null);
  const [page, setPage] = useState(1);
  const [unreadOnly, setUnreadOnly] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      setData(await listNotifications({ page, page_size: 20, unread_only: unreadOnly }));
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [page, unreadOnly]);

  useEffect(() => { void load(); }, [load]);

  async function open(item: AppNotification) {
    if (!item.is_read) {
      try {
        await markNotificationRead(item.id);
      } catch (err) {
        setError(errorMessage(err));
        return;
      }
    }
    navigate(item.link || "/notifications");
  }

  async function readAll() {
    setError("");
    try {
      const result = await markAllNotificationsRead();
      setNotice(`${result.updated} notification${result.updated === 1 ? "" : "s"} marked as read.`);
      await load();
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  return (
    <div className="mx-auto max-w-4xl px-4 py-8 sm:px-6 lg:px-8">
      <PageHeader eyebrow="Account activity" title="Notifications" subtitle="Purchase requests, orders, storage and transport updates from your own account. This page refreshes when opened; the bell checks for unread updates every 30 seconds." actions={<button type="button" className="btn-secondary" onClick={() => void readAll()}>Mark all as read</button>} />
      <div className="mb-5 flex items-center justify-between gap-3"><label className="flex items-center gap-2 text-sm text-stone-700"><input type="checkbox" className="h-4 w-4 accent-forest-700" checked={unreadOnly} onChange={(e) => { setUnreadOnly(e.target.checked); setPage(1); }} />Unread only</label><button type="button" className="btn-ghost text-xs" onClick={() => void load()} disabled={loading}>Refresh</button></div>
      {notice && <p role="status" className="mb-4 rounded-xl border border-forest-200 bg-forest-50 px-4 py-3 text-sm text-forest-800">{notice}</p>}
      {loading ? <Spinner label="Loading notifications…" /> : error ? <ErrorBanner message={error} onRetry={() => void load()} /> : data && data.items.length === 0 ? <EmptyState title={unreadOnly ? "No unread notifications" : "No notifications yet"} hint={unreadOnly ? "You are all caught up." : "Requests, orders and logistics updates will appear here."} /> : data ? (
        <>
          <ul className="space-y-3">{data.items.map((item) => (
            <li key={item.id}><button type="button" data-testid="notification-page-item" className={`card w-full p-5 text-left ${item.is_read ? "opacity-75" : "border-forest-300 bg-forest-50/50"}`} onClick={() => void open(item)}><div className="flex flex-wrap items-center gap-2"><h2 className="font-semibold text-forest-950">{item.title}</h2><StatusBadge status={item.is_read ? "read" : "unread"} />{item.notif_type === "system" && <DemoTag label="System" />}</div><p className="mt-2 text-sm text-stone-700">{item.message}</p><p className="mt-2 text-xs text-stone-400">{formatDateTime(item.created_at)} · Open related page →</p></button></li>
          ))}</ul>
          {data.pages > 1 && <nav className="mt-6 flex items-center justify-center gap-3" aria-label="Notification pages"><button type="button" className="btn-secondary" disabled={page <= 1} onClick={() => setPage((value) => value - 1)}>Previous</button><span className="text-sm text-stone-600">Page {data.page} of {data.pages}</span><button type="button" className="btn-secondary" disabled={page >= data.pages} onClick={() => setPage((value) => value + 1)}>Next</button></nav>}
        </>
      ) : null}
    </div>
  );
}
