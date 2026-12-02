import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "cn";
import { Slot } from "radix-ui";

const badgeVariants = cva(
  "group/badge inline-flex min-h-5 w-fit shrink-0 items-center justify-center gap-1 overflow-hidden rounded-sm border border-transparent px-2 text-xs font-medium whitespace-nowrap transition-colors has-data-[icon=inline-end]:pr-1.5 has-data-[icon=inline-start]:pl-1.5 aria-invalid:border-destructive [&>svg]:pointer-events-none [&>svg]:size-3!",
  {
    variants: {
      variant: {
        default: "bg-primary text-primary-foreground [a]:hover:bg-primary/85",
        secondary: "bg-secondary text-secondary-foreground [a]:hover:bg-accent",
        destructive:
          "border-destructive/35 bg-destructive/6 text-destructive [a]:hover:bg-destructive/10",
        outline: "border-border text-foreground [a]:hover:bg-accent",
        ghost: "hover:bg-accent hover:text-accent-foreground",
        link: "text-primary underline underline-offset-4 hover:decoration-2",
        victory: "border-victory/35 bg-victory/6 text-victory",
        defeat: "border-defeat/35 bg-defeat/6 text-defeat",
        unknown: "border-dashed border-unknown/50 bg-unknown/6 text-unknown",
        good: "border-good/35 bg-good/6 text-good",
        watch: "border-watch/35 bg-watch/6 text-watch",
        problem: "border-problem/35 bg-problem/6 text-problem",
        open: "bg-open text-primary-foreground",
        accomplished:
          "border-accomplished/35 bg-accomplished/6 text-accomplished",
        not_accomplished:
          "border-not-accomplished/35 bg-not-accomplished/6 text-not-accomplished",
        drill_unknown:
          "border-dashed border-drill-unknown/50 bg-drill-unknown/6 text-drill-unknown",
      },
    },
    defaultVariants: {
      variant: "default",
    },
  },
);

function Badge({
  className,
  variant = "default",
  asChild = false,
  ...props
}: React.ComponentProps<"span"> &
  VariantProps<typeof badgeVariants> & { asChild?: boolean }) {
  const Comp = asChild ? Slot.Root : "span";

  return (
    <Comp
      data-slot="badge"
      data-variant={variant}
      className={cn(badgeVariants({ variant }), className)}
      {...props}
    />
  );
}

export { Badge, badgeVariants };
