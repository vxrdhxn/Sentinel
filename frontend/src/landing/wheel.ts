/** Steps from one card to another on a wheel of `count`, the short way round. */
export function stepsTo(from: number, to: number, count: number): number {
  const ahead = (((to - from) % count) + count) % count
  return ahead > count / 2 ? ahead - count : ahead
}
