/** Browser-visible Ion token: configure a restricted token at build time. */
export function requireCesiumToken(value: string | undefined): string {
  const token = value?.trim();
  if (!token || /^(your_|optional_|placeholder)/i.test(token)) {
    throw new Error("Configure VITE_CESIUM_API_KEY with a restricted Cesium Ion token and rebuild.");
  }
  return token;
}
