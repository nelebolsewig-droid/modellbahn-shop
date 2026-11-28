import type { Metadata } from "next";
import Link from "next/link";

import { AdminShell } from "@/components/admin/admin-shell";
import { ProductList } from "@/components/admin/catalog/product-list";
import { Button } from "@/components/ui/button";

export const metadata: Metadata = { title: "Decals" };

/** The decals beside the models: the same list, only the category "Decals". */
export default function AdminDecalsPage() {
  return (
    <AdminShell>
      <>
        <div className="mb-8 flex flex-wrap items-end justify-between gap-4">
          <h1 className="text-heading sm:text-title">Decals</h1>
          <Button asChild>
            <Link href="/admin/decals/neu">Neues Decal</Link>
          </Button>
        </div>
        <ProductList decals />
      </>
    </AdminShell>
  );
}
