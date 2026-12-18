import { api, qs } from "./api";
import type { Paginated } from "../types";

export interface AppNotification {
  id: number;
  type: string;
  notif_type: string;
  title: string;
  message: string;
  link: string;
  is_read: boolean;
  created_at: string | null;
  updated_at: string | null;
}

export function listNotifications(options: { page?: number; page_size?: number; unread_only?: boolean } = {}) {
  return api<Paginated<AppNotification>>(`/notifications${qs({ ...options })}`);
}

export function getUnreadNotificationCount() {
  return api<{ unread: number }>("/notifications/unread-count");
}

export function markNotificationRead(id: number) {
  return api<AppNotification>(`/notifications/${id}/read`, { method: "POST" });
}

export function markAllNotificationsRead() {
  return api<{ updated: number; message: string }>("/notifications/read-all", { method: "POST" });
}
