import { cva, type VariantProps } from "class-variance-authority";
import type { ComponentProps } from "react";
import { cn } from "@/lib/utils";

const styles = cva(
  "inline-flex items-center justify-center gap-2 rounded-full font-semibold transition-colors disabled:opacity-50 [&_svg]:size-4 [&_svg]:shrink-0",
  {
    variants: {
      look: {
        main: "bg-rose text-on-rose hover:not-disabled:bg-rose-strong",
        soft: "bg-blush text-on-blush hover:not-disabled:bg-glow",
        line: "border bg-card text-ink hover:not-disabled:bg-muted",
        quiet: "text-soft hover:not-disabled:bg-muted hover:not-disabled:text-ink",
      },
      size: { md: "min-h-11 px-5 text-[0.95rem]", sm: "min-h-10 px-4 text-sm", icon: "size-11" },
    },
    defaultVariants: { look: "main", size: "md" },
  },
);

export function Button({ className, look, size, type = "button", ...rest }: ComponentProps<"button"> & VariantProps<typeof styles>) {
  return <button type={type} className={cn(styles({ look, size }), className)} {...rest} />;
}
