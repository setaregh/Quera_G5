import {
  FileText,
  Glasses,
  Headphones,
  KeyRound,
  Package,
  Shirt,
  ShoppingBag,
  Smartphone,
  Wallet,
  type LucideIcon,
} from "lucide-react";
import type { Kind } from "@/features/cases/types/case";

export const kindIcons: Record<Kind, LucideIcon> = {
  earbuds: Headphones,
  phone: Smartphone,
  bag: ShoppingBag,
  wallet: Wallet,
  keys: KeyRound,
  glasses: Glasses,
  clothing: Shirt,
  documents: FileText,
  other: Package,
};
