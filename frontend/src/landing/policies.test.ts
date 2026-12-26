import { expect, it } from 'vitest'

import { POLICIES, violations } from './policies.ts'

function lateOn(day: number): number[] {
  return POLICIES.map((policy) => violations(policy, day))
}

it('breaks a policy only after its last day has passed', () => {
  expect(lateOn(2)).toEqual([0, 0, 0])
  expect(lateOn(3)).toEqual([1, 1, 0])
  expect(lateOn(7)).toEqual([1, 1, 0])
  expect(lateOn(8)).toEqual([1, 1, 3])
})
