export const regularStart = "06:00";
export const regularEnd = "18:00";

const firstHour = Number(regularStart.slice(0, 2));
const lastHour = Number(regularEnd.slice(0, 2));

export const regularSlots = Array.from({length: lastHour - firstHour + 1}, (_, index) =>
  String(firstHour + index).padStart(2, "0") + ":00",
);

export function slotFor(time: string) {
  return time > regularEnd ? time : time.slice(0, 2) + ":00";
}
