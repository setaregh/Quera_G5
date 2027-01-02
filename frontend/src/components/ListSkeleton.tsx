import { ListPanelBody } from "./ListPanel";
import { Skeleton } from "./ui/skeleton";

const widths = ["w-1/3", "w-2/5", "w-1/4", "w-1/3", "w-1/2", "w-1/4"];

export function ListSkeleton() {
  return (
    <ListPanelBody>
      <div className="grid gap-1" aria-hidden="true">
        {widths.map((width, row) => (
          <span key={row} className="flex items-center gap-2.5 px-2 py-2">
            <Skeleton className="size-8 flex-none" />
            <span className="grid flex-1 gap-2">
              <Skeleton className={`h-3 ${width}`} />
              <Skeleton className="h-2.5 w-2/3" />
            </span>
          </span>
        ))}
      </div>
    </ListPanelBody>
  );
}
