import Link from "next/link";
import { Container } from "@/components/ui/container";

const footerLinks = [
  { href: "/#top", label: "Home" },
  { href: "/#catalogue", label: "Storefront" },
  { href: "/#about", label: "About NexCart" },
];

export function SiteFooter() {
  return (
    <footer className="bg-[#14251e] py-10 text-white sm:py-12">
      <Container className="flex flex-col gap-8 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <Link
            href="/#top"
            className="text-xl font-semibold tracking-tight focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-white"
          >
            NexCart<span className="text-[#8bd2a7]">.</span>
          </Link>
          <p className="mt-3 max-w-sm text-sm leading-6 text-white/65">
            A thoughtful shopping experience, taking shape.
          </p>
        </div>
        <nav aria-label="Footer navigation" className="flex flex-wrap gap-x-6 gap-y-3">
          {footerLinks.map((item) => (
            <Link
              key={item.href}
              href={item.href}
              className="text-sm text-white/75 transition hover:text-white focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-white"
            >
              {item.label}
            </Link>
          ))}
        </nav>
        <p className="text-xs text-white/50">
          © NexCart
        </p>
      </Container>
    </footer>
  );
}
