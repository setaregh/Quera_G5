import { useEffect, useRef } from "react";
import { FolderOpen, PackageSearch } from "lucide-react";
import { useSection } from "@/app/hooks/useSection";
import { InventoryPage } from "@/features/inventory/components/InventoryPage";
import { SupportPage } from "@/features/support/components/SupportPage";
import { go, useAddress } from "@/lib/address";
import { MenuItem } from "./MenuItem";
import { WorkspaceLayout } from "./WorkspaceLayout";

const sections = ["cases", "items"] as const;
type Section = (typeof sections)[number];

export default function OperatorWorkspace({
  onSignOut,
}: {
  onSignOut: () => void;
}) {
  const { href } = useAddress();
  const section = useSection(sections);
  const visited = useRef({ cases: "/cases", items: "/items" });
  useEffect(() => {
    if (section) visited.current[section] = href;
  }, [section, href]);

  const openIn = (target: Section, id: string) => {
    const [, search] = visited.current[target].split("?");
    go(`/${target}/${id}${search ? `?${search}` : ""}`);
  };
  const inventory = section === "items";

  return (
    <WorkspaceLayout
      showSaving={inventory}
      onSignOut={onSignOut}
      menu={
        <nav
          className="flex gap-1 max-queue:order-last max-queue:w-full max-queue:*:flex-1"
          aria-label="بخش‌های پنل"
        >
          <MenuItem
            Icon={FolderOpen}
            label="پرونده‌ها"
            current={!inventory}
            onClick={() => go(visited.current.cases)}
          />
          <MenuItem
            Icon={PackageSearch}
            label="وسایل پیداشده"
            current={inventory}
            onClick={() => go(visited.current.items)}
          />
        </nav>
      }
    >
      {inventory ? (
        <InventoryPage openCase={(id) => openIn("cases", id)} />
      ) : (
        <SupportPage openItem={(id) => openIn("items", id)} />
      )}
    </WorkspaceLayout>
  );
}
