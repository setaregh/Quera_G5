import { types } from "../workflow";

export function Options({
  values = types,
}: {
  values?: Record<string, string>;
}) {
  return Object.entries(values).map(([value, label]) => (
    <option key={value} value={value}>
      {label}
    </option>
  ));
}
