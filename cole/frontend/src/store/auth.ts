import { create } from "zustand";
import { persist } from "zustand/middleware";
import type { SessionInfo } from "../lib/types";

interface AuthState {
  session: SessionInfo | null;
  setSession: (s: SessionInfo | null) => void;
  logout: () => void;
  can: (perm: string) => boolean;
}

export const useAuth = create<AuthState>()(
  persist(
    (set, get) => ({
      session: null,
      setSession: (s) => set({ session: s }),
      logout: () => set({ session: null }),
      can: (perm) => {
        const p = get().session?.permissions ?? [];
        return p.includes(perm) || p.includes("manage_groups");
      },
    }),
    { name: "cole-auth" }
  )
);
