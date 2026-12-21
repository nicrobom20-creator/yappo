/** Whether the free daily lesson cap should hide the lesson. Premium never hits this. */
export function lessonLimitBlocked(user: {
  premium?: boolean;
  usage?: { lessons?: number; lessons_limit?: number | null };
} | null | undefined): boolean {
  if (!user || user.premium) return false;
  const limit = user.usage?.lessons_limit;
  if (limit == null) return false;
  return (user.usage?.lessons ?? 0) >= limit;
}
