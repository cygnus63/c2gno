// "City, Country" label for one exhibition location. Pure function.
import { COUNTRY_DATA } from "../countries.js?v=20260914";

export function formatPlace(countryId, cityKo, cityEn, lang) {
  const country = COUNTRY_DATA[countryId];
  const countryName = country ? (lang === "ko" ? country.nameKo : country.nameEn) : "";
  const cityName = lang === "ko" ? (cityKo || cityEn) : (cityEn || cityKo);
  if (cityName && countryName) return `${cityName}, ${countryName}`;
  return countryName || cityName || "";
}
