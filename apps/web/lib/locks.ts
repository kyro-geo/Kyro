/**
 * Lock states (FR-10.14, FT-114). The API decides; the page only mirrors it. A feature is open when
 * the account's rights say so (fully or in part); otherwise the lock names the cheapest plan that
 * has it, from the same plan configuration the server reads.
 */
export type FeatureValue = boolean | string;
export type PlanFeatures = {
  id: string;
  name: string;
  rank: number;
  features: Record<string, FeatureValue>;
};
export type Lock = { id: string | null; name: string | null };

const open = (value: FeatureValue | undefined) => value !== undefined && value !== false;

export function lockFor(
  plans: PlanFeatures[],
  rights: Record<string, FeatureValue>,
  feature: string,
): Lock | null {
  if (open(rights[feature])) return null;
  const plan = [...plans].sort((a, b) => a.rank - b.rank).find((p) => open(p.features[feature]));
  return plan ? { id: plan.id, name: plan.name } : { id: null, name: null };
}
