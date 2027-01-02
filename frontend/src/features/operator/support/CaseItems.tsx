import { PackageCheck } from "lucide-react";
import { Button } from "../../../design-system";
import { types, type HeldItem } from "../../../shared/workflow";
import { kindIcons } from "../../cases/kindIcons";
import { ItemStatusBadge } from "../inventory/ItemStatusBadge";

export function CaseItems({
  held,
  openItem,
}: {
  held: HeldItem[];
  openItem: (id: string) => void;
}) {
  return (
    <>
      <hr className="border-line" />
      <h3 className="flex items-center gap-2 font-medium">
        <PackageCheck className="text-primary" size={18} aria-hidden="true" />
        وسیلهٔ این پرونده
      </h3>
      <ul className="grid gap-2" role="list">
        {held.map(({ item, codes, kind, status }) => {
          const Icon = kindIcons[kind];
          return (
            <li
              key={item}
              className="flex flex-wrap items-center gap-2 rounded-control bg-canvas p-2 text-sm"
            >
              <Icon
                className="flex-none text-primary"
                size={16}
                aria-hidden="true"
              />
              <span className="min-w-0 flex-1">
                {types[kind]} · <bdi>{codes.join(" / ")}</bdi>
              </span>
              <ItemStatusBadge
                small
                status={status === "active" ? "reserved" : "delivered"}
              />
              <Button
                variant="secondary"
                size="compact"
                className="w-full"
                onClick={() => openItem(item)}
              >
                مشاهدهٔ وسیله
              </Button>
            </li>
          );
        })}
      </ul>
    </>
  );
}
