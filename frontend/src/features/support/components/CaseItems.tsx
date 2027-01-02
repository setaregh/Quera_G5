import { PackageCheck } from "lucide-react";
import { Button } from "@/components/ui/button";
import { kindNames } from "@/features/cases/constants/kinds";
import type { HeldItem } from "@/features/support/types/staff-case";
import { kindIcons } from "@/features/cases/constants/kind-icons";
import { ItemStatusBadge } from "@/features/inventory/components/ItemStatusBadge";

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
                {kindNames[kind]} · <bdi>{codes.join(" / ")}</bdi>
              </span>
              <ItemStatusBadge
                size="sm"
                status={status === "active" ? "reserved" : "delivered"}
              />
              <Button
                variant="outline"
                size="sm"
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
