/** Browser API client. It only ever talks to the FastAPI backend; no model keys live in the frontend. */
export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

const TOKEN_KEY = "fitguide.token";
const USER_KEY = "fitguide.user";

export type Role = "member" | "trainer" | "admin";

export interface SessionUser {
  id: number;
  email: string;
  full_name: string;
  role: Role;
  gym_id: number;
  gym_name: string;
}

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

export function saveSession(token: string, user: SessionUser): void {
  window.localStorage.setItem(TOKEN_KEY, token);
  window.localStorage.setItem(USER_KEY, JSON.stringify(user));
}

export function clearSession(): void {
  window.localStorage.removeItem(TOKEN_KEY);
  window.localStorage.removeItem(USER_KEY);
}

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(TOKEN_KEY);
}

export function getUser(): SessionUser | null {
  if (typeof window === "undefined") return null;
  const raw = window.localStorage.getItem(USER_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw) as SessionUser;
  } catch {
    return null;
  }
}

interface RequestOptions {
  method?: "GET" | "POST" | "PUT" | "DELETE";
  json?: unknown;
}

export async function api<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;

  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, {
      method: options.method ?? "GET",
      headers,
      body: options.json !== undefined ? JSON.stringify(options.json) : undefined,
      cache: "no-store",
    });
  } catch {
    throw new ApiError("We could not reach FitGuide. Check your connection and try again.", 0);
  }

  if (!response.ok) {
    let message = "Something went wrong. Please try again.";
    try {
      const data = (await response.json()) as { detail?: unknown };
      if (typeof data.detail === "string") message = data.detail;
    } catch {
      // keep the generic message
    }
    if (response.status === 401 && token) {
      clearSession();
      if (typeof window !== "undefined" && !window.location.pathname.startsWith("/login")) {
        window.location.href = "/login";
      }
    }
    throw new ApiError(message, response.status);
  }
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

export const EQUIPMENT_LABELS: Record<string, string> = {
  bodyweight: "Bodyweight",
  dumbbell: "Dumbbells",
  kettlebell: "Kettlebell",
  resistance_band: "Resistance band",
  barbell: "Barbell",
  machine: "Machines",
  cable: "Cable station",
  pull_up_bar: "Pull-up bar",
  cardio_machine: "Cardio machine",
};

export const GOAL_LABELS: Record<string, string> = {
  general_fitness: "General fitness",
  strength: "Build strength",
  fat_loss: "Fat loss",
  mobility: "Mobility",
  endurance: "Endurance",
};

export const DAY_LABELS: Record<string, string> = {
  mon: "Mon",
  tue: "Tue",
  wed: "Wed",
  thu: "Thu",
  fri: "Fri",
  sat: "Sat",
  sun: "Sun",
};

export const DAY_KEYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"] as const;

export interface PlanItem {
  day: number;
  exercise_slug: string;
  sets: number | null;
  reps: string | null;
  rest_seconds: number | null;
}

export interface Exercise {
  slug: string;
  name: string;
  muscle_group: string;
  equipment: string;
  level: string;
  explanation: string;
}

export interface Plan {
  id: number;
  title: string;
  summary?: string;
  status: "pending" | "approved" | "rejected" | "superseded" | "none";
  message?: string;
  items: PlanItem[];
  disclaimer?: string;
}
