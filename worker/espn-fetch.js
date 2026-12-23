export function createEspnFetch(egressBinding) {
  if (!egressBinding || typeof egressBinding.fetch !== "function") {
    throw new Error("The ESPN_EGRESS VPC binding is not configured.");
  }

  return (input, init) => egressBinding.fetch(input, init);
}
