"use client";
import {
  ArrowRight,
  ArrowCounterClockwise,
  CaretDown,
  ClockCounterClockwise,
  Check,
  Lightning,
  Microphone,
  MapPin,
  PaperPlaneRight,
  ShoppingBag,
  Stop,
  Translate,
  X,
} from "@phosphor-icons/react";

const MAP = {
  mic: Microphone,
  check: Check,
  x: X,
  arrow: ArrowRight,
  pin: MapPin,
  bolt: Lightning,
  caret: CaretDown,
  globe: Translate,
  cart: ShoppingBag,
  send: PaperPlaneRight,
  stop: Stop,
  history: ClockCounterClockwise,
  again: ArrowCounterClockwise,
};

export type IconName = keyof typeof MAP;

export function Icon({ name, className = "h-6 w-6" }: { name: IconName; className?: string }) {
  const C = MAP[name];
  return <C weight="bold" className={className} aria-hidden />;
}
