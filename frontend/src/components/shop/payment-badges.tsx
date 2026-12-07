"use client";

import { cn } from "@/lib/utils";
import { useT } from "@/lib/i18n/client";
import { m } from "@/lib/i18n/locale";

/*
 * The marks of the ways to pay on SumUp's page, unchanged in shape and in each brand's own
 * colour (paths from Simple Icons, CC0; the card is adp's own; the brands' acceptance-mark rules apply: shown only
 * to say the shop takes them, not altered, not recoloured).
 */
const MARKS = {
  paypal: {
    color: "#003087",
    path: "M7.016 19.198h-4.2a.562.562 0 0 1-.555-.65L5.093.584A.692.692 0 0 1 5.776 0h7.222c3.417 0 5.904 2.488 5.846 5.5-.006.25-.027.5-.066.747A6.794 6.794 0 0 1 12.071 12H8.743a.69.69 0 0 0-.682.583l-.325 2.056-.013.083-.692 4.39-.015.087zM19.79 6.142c-.01.087-.01.175-.023.261a7.76 7.76 0 0 1-7.695 6.598H9.007l-.283 1.795-.013.083-.692 4.39-.134.843-.014.088H6.86l-.497 3.15a.562.562 0 0 0 .555.65h3.612c.34 0 .63-.249.683-.585l.952-6.031a.692.692 0 0 1 .683-.584h2.126a6.793 6.793 0 0 0 6.707-5.752c.306-1.95-.466-3.744-1.89-4.906z",
  },
  applepay: {
    color: "#000000",
    path: "M2.15 4.318a42.16 42.16 0 0 0-.454.003c-.15.005-.303.013-.452.04a1.44 1.44 0 0 0-1.06.772c-.07.138-.114.278-.14.43-.028.148-.037.3-.04.45A10.2 10.2 0 0 0 0 6.222v11.557c0 .07.002.138.003.207.004.15.013.303.04.452.027.15.072.291.142.429a1.436 1.436 0 0 0 .63.63c.138.07.278.115.43.142.148.027.3.036.45.04l.208.003h20.194l.207-.003c.15-.004.303-.013.452-.04.15-.027.291-.071.428-.141a1.432 1.432 0 0 0 .631-.631c.07-.138.115-.278.141-.43.027-.148.036-.3.04-.45.002-.07.003-.138.003-.208l.001-.246V6.221c0-.07-.002-.138-.004-.207a2.995 2.995 0 0 0-.04-.452 1.446 1.446 0 0 0-1.2-1.201 3.022 3.022 0 0 0-.452-.04 10.448 10.448 0 0 0-.453-.003zm0 .512h19.942c.066 0 .131.002.197.003.115.004.25.01.375.032.109.02.2.05.287.094a.927.927 0 0 1 .407.407.997.997 0 0 1 .094.288c.022.123.028.258.031.374.002.065.003.13.003.197v11.552c0 .065 0 .13-.003.196-.003.115-.009.25-.032.375a.927.927 0 0 1-.5.693 1.002 1.002 0 0 1-.286.094 2.598 2.598 0 0 1-.373.032l-.2.003H1.906c-.066 0-.133-.002-.196-.003a2.61 2.61 0 0 1-.375-.032c-.109-.02-.2-.05-.288-.094a.918.918 0 0 1-.406-.407 1.006 1.006 0 0 1-.094-.288 2.531 2.531 0 0 1-.032-.373 9.588 9.588 0 0 1-.002-.197V6.224c0-.065 0-.131.002-.197.004-.114.01-.248.032-.375.02-.108.05-.199.094-.287a.925.925 0 0 1 .407-.406 1.03 1.03 0 0 1 .287-.094c.125-.022.26-.029.375-.032.065-.002.131-.002.196-.003zm4.71 3.7c-.3.016-.668.199-.88.456-.191.22-.36.58-.316.918.338.03.675-.169.888-.418.205-.258.345-.603.308-.955zm2.207.42v5.493h.852v-1.877h1.18c1.078 0 1.835-.739 1.835-1.812 0-1.07-.742-1.805-1.808-1.805zm.852.719h.982c.739 0 1.161.396 1.161 1.089 0 .692-.422 1.092-1.164 1.092h-.979zm-3.154.3c-.45.01-.83.28-1.05.28-.235 0-.593-.264-.981-.257a1.446 1.446 0 0 0-1.23.747c-.527.908-.139 2.255.374 2.995.249.366.549.769.944.754.373-.014.52-.242.973-.242.454 0 .586.242.98.235.41-.007.667-.366.915-.733.286-.417.403-.82.41-.841-.007-.008-.79-.308-.797-1.209-.008-.754.615-1.113.644-1.135-.352-.52-.9-.578-1.09-.593a1.123 1.123 0 0 0-.092-.002zm8.204.397c-.99 0-1.606.533-1.652 1.256h.777c.072-.358.369-.586.845-.586.502 0 .803.266.803.711v.309l-1.097.064c-.951.054-1.488.484-1.488 1.184 0 .72.548 1.207 1.332 1.207.526 0 1.032-.281 1.264-.727h.019v.659h.788v-2.76c0-.803-.62-1.317-1.591-1.317zm1.94.072l1.446 4.009c0 .003-.073.24-.073.247-.125.41-.33.571-.711.571-.069 0-.206 0-.267-.015v.666c.06.011.267.019.335.019.83 0 1.226-.312 1.568-1.283l1.5-4.214h-.868l-1.012 3.259h-.015l-1.013-3.26zm-1.167 2.189v.316c0 .521-.45.917-1.024.917-.442 0-.731-.228-.731-.579 0-.342.278-.56.769-.593z",
  },
  googlepay: {
    color: "#4285F4",
    path: "M3.963 7.235A3.963 3.963 0 00.422 9.419a3.963 3.963 0 000 3.559 3.963 3.963 0 003.541 2.184c1.07 0 1.97-.352 2.627-.957.748-.69 1.18-1.71 1.18-2.916a4.722 4.722 0 00-.07-.806H3.964v1.526h2.14a1.835 1.835 0 01-.79 1.205c-.356.241-.814.379-1.35.379-1.034 0-1.911-.697-2.225-1.636a2.375 2.375 0 010-1.517c.314-.94 1.191-1.636 2.225-1.636a2.152 2.152 0 011.52.594l1.132-1.13a3.808 3.808 0 00-2.652-1.033zm6.501.55v6.9h.886V11.89h1.465c.603 0 1.11-.196 1.522-.588a1.911 1.911 0 00.635-1.464 1.92 1.92 0 00-.635-1.456 2.125 2.125 0 00-1.522-.598zm2.427.85a1.156 1.156 0 01.823.365 1.176 1.176 0 010 1.686 1.171 1.171 0 01-.877.357H11.35V8.635h1.487a1.156 1.156 0 01.054 0zm4.124 1.175c-.842 0-1.477.308-1.907.925l.781.491c.288-.417.68-.626 1.175-.626a1.255 1.255 0 01.856.323 1.009 1.009 0 01.366.785v.202c-.34-.193-.774-.289-1.3-.289-.617 0-1.11.145-1.479.434-.37.288-.554.677-.554 1.165a1.476 1.476 0 00.525 1.156c.35.308.785.463 1.305.463.61 0 1.098-.27 1.465-.81h.038v.655h.848v-2.909c0-.61-.19-1.09-.568-1.44-.38-.35-.896-.525-1.551-.525zm2.263.154l1.946 4.422-1.098 2.38h.915L24 9.963h-.965l-1.368 3.391h-.02l-1.406-3.39zm-2.146 2.368c.494 0 .88.11 1.156.33 0 .372-.147.696-.44.973a1.413 1.413 0 01-.997.414 1.081 1.081 0 01-.69-.232.708.708 0 01-.293-.578c0-.257.12-.47.363-.647.24-.173.54-.26.9-.26Z",
  },
} as const;

type Mark = keyof typeof MARKS | "card";

/** The ways to pay on SumUp's page, in the order customers look for them. */
export const SUMUP_METHODS: readonly {
  name: string;
  marks: readonly Mark[];
}[] = [
  { name: m("Karte"), marks: ["card"] },
  { name: "PayPal", marks: ["paypal"] },
  { name: m("Apple Pay"), marks: ["applepay"] },
  { name: m("Google Pay"), marks: ["googlepay"] },
];

/** adp's own card: a raised plate in the shop's orange, with chip and stripe. */
function CardMark({ className }: { className?: string }) {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 28 20"
      className={cn("shrink-0", className)}
      fill="none"
    >
      <rect x="1" y="2.5" width="26" height="17" rx="2.5" fill="#C94B1A" />
      <rect x="1" y="1" width="26" height="17" rx="2.5" fill="#E8632B" />
      <rect x="1" y="5" width="26" height="3" fill="#26211E" opacity="0.85" />
      <rect x="4.5" y="10.5" width="5" height="4" rx="0.8" fill="#FAF6F0" />
      <path
        d="M13 13h6 M13 15.5h9"
        stroke="#FAF6F0"
        strokeWidth="1.2"
        strokeLinecap="round"
      />
    </svg>
  );
}

function Logo({ mark, className }: { mark: Mark; className?: string }) {
  if (mark === "card") return <CardMark className={className} />;
  const { color, path } = MARKS[mark];
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 24 24"
      className={cn("shrink-0", className)}
      fill={color}
    >
      <path d={path} />
    </svg>
  );
}

/**
 * Means of payment as large, raised tiles with their marks, seen at a glance before paying.
 * With ``onChoose`` each tile is a button that opens SumUp's page straight away; the
 * customer picks the way to pay there (SumUp offers no way to preselect it).
 */
export function PaymentBadges({
  className,
  size = "lg",
  onChoose,
  disabled = false,
}: {
  className?: string;
  size?: "md" | "lg";
  onChoose?: () => void;
  disabled?: boolean;
}) {
  const t = useT();
  const tile = cn(
    "flex items-center gap-2 rounded-md border border-line-strong bg-white font-semibold text-ink",
    "shadow-[0_1px_0_var(--line-strong),0_3px_8px_-4px_rgb(38_33_30/0.35)]",
    size === "lg" ? "px-4 py-2 text-body" : "px-3 py-1.5 text-small",
  );
  const pressable = cn(
    tile,
    "cursor-pointer transition-[transform,box-shadow,border-color] duration-150",
    "hover:-translate-y-0.5 hover:border-accent hover:shadow-[0_2px_0_var(--line-strong),0_8px_14px_-6px_rgb(38_33_30/0.4)]",
    "active:translate-y-0 disabled:cursor-wait disabled:opacity-60",
  );
  return (
    <ul
      aria-label={t("Zahlungsarten")}
      className={cn("flex flex-wrap gap-2", className)}
    >
      {SUMUP_METHODS.map((method) => {
        const content = (
          <>
            {method.marks.map((mark) => (
              <Logo
                key={mark}
                mark={mark}
                className={size === "lg" ? "size-7" : "size-5"}
              />
            ))}
            <span>{t(method.name)}</span>
          </>
        );
        return (
          <li key={method.name} className={onChoose ? undefined : tile}>
            {onChoose ? (
              <button
                type="button"
                className={pressable}
                onClick={onChoose}
                disabled={disabled}
                aria-label={t("Mit {name} bezahlen", { name: t(method.name) })}
              >
                {content}
              </button>
            ) : (
              content
            )}
          </li>
        );
      })}
    </ul>
  );
}
