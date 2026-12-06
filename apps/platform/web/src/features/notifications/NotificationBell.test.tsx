import { renderWithQuery } from "@hif/web/testing";
import { fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { Notice } from "@/api/client";

import { appHref, badgeText } from "./link";
import { NotificationBell } from "./NotificationBell";

const api = vi.hoisted(() => ({
  notices: [] as Notice[],
  unread: 0,
  unreadCalls: 0,
  markNoticeRead: vi.fn<(id: number) => Promise<void>>(() => Promise.resolve()),
}));

vi.mock("@/api/client", () => ({
  syncProfile: () => Promise.resolve(),
  unreadCount: () => {
    api.unreadCalls += 1;
    return Promise.resolve(api.unread);
  },
  listNotices: () => Promise.resolve(api.notices),
  markNoticeRead: api.markNoticeRead,
  markAllNoticesRead: () => Promise.resolve(),
}));

function notice(id: number, kind: string, read = false): Notice {
  return {
    id,
    case_id: 7,
    kind,
    title: `Aviso ${String(id)}`,
    body: "«Parque» pasó a: admitido a trámite.\nÚltimo paso: admitir a trámite",
    action_url: "/casos/7",
    created_at: "2026-12-06T09:00:00Z",
    read_at: read ? "2026-12-06T09:05:00Z" : null,
  };
}

const assign = vi.fn();

beforeEach(() => {
  vi.stubGlobal("location", { assign, search: "", origin: "http://localhost" });
});

afterEach(() => {
  api.notices = [];
  api.unread = 0;
  api.unreadCalls = 0;
  vi.clearAllMocks();
  vi.unstubAllGlobals();
});

describe("badgeText", () => {
  it("hides at 0 and caps at 9+", () => {
    expect(badgeText(0)).toBeNull();
    expect(badgeText(3)).toBe("3");
    expect(badgeText(9)).toBe("9");
    expect(badgeText(10)).toBe("9+");
  });
});

describe("appHref", () => {
  it("opens a role-screen link as the server wrote it", () => {
    expect(appHref("/?screen=vecino&caso=42", "titular")).toBe("/?screen=vecino&caso=42");
  });

  it("opens an older case link on the reader's own screen, not always the evaluador's", () => {
    expect(appHref("/casos/42", "titular")).toBe("?screen=titular&caso=42");
    expect(appHref("/casos/42", "vecino")).toBe("?screen=vecino&caso=42");
    expect(appHref("/casos/42", "evaluador")).toBe("?screen=evaluador&caso=42");
  });

  it("never leaves the app", () => {
    expect(appHref("javascript:alert(1)", "vecino")).toBe("?");
    expect(appHref("//evil.example", "vecino")).toBe("?");
    expect(appHref("https://evil.example", "vecino")).toBe("?");
  });
});

describe("NotificationBell", () => {
  it("shows the unread count, capped at 9+", async () => {
    api.unread = 12;
    renderWithQuery(<NotificationBell home="titular" />);

    expect(await screen.findByText("9+")).toBeInTheDocument();
  });

  it("shows no badge when nothing is unread", async () => {
    renderWithQuery(<NotificationBell home="titular" />);

    await waitFor(() => {
      expect(api.unreadCalls).toBeGreaterThan(0);
    });
    expect(screen.getByRole("button", { name: "Notificaciones" })).toBeInTheDocument();
    expect(screen.queryByText("0")).toBeNull();
  });

  it("says so when the inbox is empty", async () => {
    renderWithQuery(<NotificationBell home="titular" />);
    fireEvent.click(screen.getByRole("button", { name: /Notificaciones/ }));

    expect(await screen.findByText("No tienes notificaciones")).toBeInTheDocument();
  });

  it("marks action-required notices apart and opens a notice after marking it read", async () => {
    api.unread = 2;
    api.notices = [notice(2, "action_required"), notice(1, "state_changed")];
    renderWithQuery(<NotificationBell home="titular" />);
    fireEvent.click(await screen.findByRole("button", { name: /2 sin leer/ }));

    expect(await screen.findByText("Requiere tu acción")).toBeInTheDocument();
    fireEvent.click(screen.getByText("Aviso 2"));

    await waitFor(() => {
      expect(assign).toHaveBeenCalledWith("?screen=titular&caso=7"); // an older link, on the reader's screen
    });
    expect(api.markNoticeRead).toHaveBeenCalledWith(2);
  });
});
