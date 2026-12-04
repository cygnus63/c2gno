import { localStore } from "./storage.js?v=20260927";
import "./app.js?v=20261005";
import { COUNTRY_DATA } from "./countries.js?v=20260914";
import { showNotice } from "./status.js";

// Cache the request itself so concurrent callers for one country share a single fetch
// (a failure still resolves to [] and stays cached).
const _citiesCache = {};
function getCitiesData(iso2) {
  if (!_citiesCache[iso2]) {
    _citiesCache[iso2] = (async () => {
      try {
        const res = await fetch(`/api/public/cities?country=${iso2}`);
        return res.ok ? await res.json() : [];
      } catch {
        return [];
      }
    })();
  }
  return _citiesCache[iso2];
}

/**
 * c2gno - World Map
 * - Countries with exhibitions are highlighted.
 * - Zooming into a country shows city-level exhibition pins.
 * - Pins keep a stable visual size while the map zooms.
 * - Tooltips are bilingual and use the global language setting.
 */

const WORLD_GEO_URL = "https://cdn.jsdelivr.net/npm/world-atlas@2/countries-110m.json";
const REGIONAL_GEO_URL = (iso2) =>
  `https://code.highcharts.com/mapdata/countries/${iso2}/${iso2}-all.topo.json`;

const CONTINENTS_CONFIG = {
  all: { center: [68, 48], scale: 2.0 },
  asia: { center: [127.5, 36.5], scale: 6.0 },
  europe: { center: [15, 52], scale: 3.2 },
  africa: { center: [20, 3], scale: 2.2 },
  "north-america": { center: [-100, 45], scale: 2.1 },
  "south-america": { center: [-60, -20], scale: 2.2 },
  oceania: { center: [135, -25], scale: 2.6 },
  antarctica: { center: [0, -80], scale: 1.8 },
};

const DEFAULT_CONTINENT = "all";
const GRID_SIZE = 40;
const TOOLTIP_HIDE_DELAY = 400;
const TOOLTIP_MARGIN = 8;
const TOOLTIP_OFFSET = 16;
const ZOOM_DURATION = 750;

function escapeHtml(value) {
  if (!value) return "";
  return String(value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

const isTouchDevice = () => 
  window.matchMedia("(hover: none) and (pointer: coarse)").matches || 
  ("ontouchstart" in window) || 
  navigator.maxTouchPoints > 0;

function getLang() {
  return localStore.getItem("c2gno.lang") || "ko";
}

function normalizeCountryId(value) {
  if (value === null || value === undefined) return null;

  const raw = String(value).trim();
  if (!raw) return null;

  return /^\d+$/.test(raw) ? raw.padStart(3, "0") : raw;
}

function countryIdFromFeature(feature) {
  return normalizeCountryId(feature?.id);
}

function normalizeName(value) {
  return String(value ?? "").trim().toLowerCase();
}

function toCoordinate(value) {
  if (value === null || value === undefined || value === "") return null;

  const coord = Number(value);
  return Number.isFinite(coord) ? coord : null;
}

function hasUsableCoordinates(lat, lng) {
  return lat !== null && lng !== null && !(lat === 0 && lng === 0);
}

function localizedCountryName(countryId, lang, fallback = "Unknown") {
  const country = COUNTRY_DATA[countryId];
  if (!country) return fallback;
  return lang === "ko" ? country.nameKo : country.nameEn;
}

function localizedTitle(exhibition, lang) {
  return lang === "ko"
    ? (exhibition.title_ko || exhibition.title_en || exhibition.slug)
    : (exhibition.title_en || exhibition.title_ko || exhibition.slug);
}

function exhibitionUrl(slug) {
  return `/exhibitions/${encodeURIComponent(slug || "")}`;
}

class WorldMap {
  constructor() {
    this.stage = document.getElementById("map-stage");
    this.viewport = document.getElementById("map-viewport");
    this.tooltip = document.getElementById("map-tooltip");
    this.chips = [...document.querySelectorAll(".continent-chip")];

    this.width = this.viewport?.clientWidth || 960;
    this.height = this.viewport?.clientHeight || 600;

    this.currentK = 1;
    this.exhibitionsData = [];
    this.hideTimer = null;
    this.regionLoadToken = 0;
    this.selectedCountryId = null;
    this.visitedCountryIds = new Set();

    this.init();
  }

  async init() {
    if (!this.stage || !this.viewport) return;

    if (typeof d3 !== "undefined") {
      this.setupSVG();
      this.setupZoom();
      this.bindControls();
      this.bindTooltipHover();
    }

    await this.fetchExhibitions();
    if (typeof d3 !== "undefined") await this.loadWorldGeo();
  }

  setupSVG() {
    this.stage.innerHTML = "";

    this.svg = d3.select(this.stage)
      .append("svg")
      .attr("id", "world-map-svg")
      .attr("width", "100%")
      .attr("height", "100%")
      .attr("viewBox", `0 0 ${this.width} ${this.height}`)
      .attr("preserveAspectRatio", "xMidYMid meet");

    this.drawGrid();

    this.g = this.svg.append("g").attr("class", "map-main-group");
    this.landGroup = this.g.append("g").attr("class", "land-group");
    this.regionsGroup = this.g.append("g").attr("class", "regions-group");
    this.pinsGroup = this.g.append("g").attr("class", "pins-group");

    this.projection = d3.geoMercator()
      .scale(this.width / 6.5)
      .translate([this.width / 2, this.height / 1.5]);

    this.pathGen = d3.geoPath().projection(this.projection);

    // Create a planar projection to avoid winding order issues with Highcharts TopoJSON
    const proj = this.projection;
    this.planarPathGen = d3.geoPath().projection(d3.geoTransform({
      point: function(x, y) {
        const p = proj([x, y]);
        if (p) this.stream.point(p[0], p[1]);
      }
    }));
  }

  drawGrid() {
    const defs = this.svg.append("defs");
    const pattern = defs.append("pattern")
      .attr("id", "map-grid")
      .attr("width", GRID_SIZE)
      .attr("height", GRID_SIZE)
      .attr("patternUnits", "userSpaceOnUse");

    pattern.append("path")
      .attr("d", `M ${GRID_SIZE} 0 L 0 0 0 ${GRID_SIZE}`)
      .attr("fill", "none")
      .attr("stroke", "var(--line)")
      .attr("stroke-width", 0.75)
      .attr("stroke-dasharray", "2,4");

    this.svg.append("rect")
      .attr("class", "map-grid-background")
      .attr("x", -200)
      .attr("y", -100)
      .attr("width", this.width + 400)
      .attr("height", this.height + 200)
      .attr("fill", "url(#map-grid)")
      .attr("opacity", 0.6);
  }

  async fetchExhibitions() {
    try {
      const res = await fetch("/api/public/exhibitions");
      if (!res.ok) throw new Error(`HTTP ${res.status}`);

      const list = await res.json();
      const exhibitions = Array.isArray(list) ? list : [];

      const unnormalizedList = [];
      for (const exhibition of exhibitions) {
        if (exhibition.locations && exhibition.locations.length > 0) {
          for (const loc of exhibition.locations) {
            unnormalizedList.push({
              ...exhibition,
              country_id: loc.country_id || exhibition.country_id,
              city_ko: loc.city_ko || exhibition.city_ko,
              city_en: loc.city_en || exhibition.city_en,
              latitude: loc.latitude !== null ? loc.latitude : exhibition.latitude,
              longitude: loc.longitude !== null ? loc.longitude : exhibition.longitude,
              location_id: loc.id,
            });
          }
        } else {
          unnormalizedList.push(exhibition);
        }
      }

      this.renderExhibitionLinks(unnormalizedList);

      // Normalize exhibitions; for those without coordinates, try async city lookup
      this.exhibitionsData = await Promise.all(
        unnormalizedList.map((exhibition) => this.normalizeExhibition(exhibition))
      );
    } catch (err) {
      console.error("Failed to fetch exhibitions", err);
      showNotice(document.querySelector('.map-wrapper'), getLang() === 'ko' ? "전시 목록을 불러오지 못했습니다." : "Failed to load exhibitions.");
      const list = document.getElementById('map-exhibition-links');
      if (list) list.innerHTML = '<li><span lang="ko">전시 목록을 불러오지 못했습니다. 새로고침해주세요.</span><span lang="en">Could not load exhibitions. Please reload.</span></li>';
    }
  }

  renderExhibitionLinks(exhibitions) {
    const list = document.getElementById('map-exhibition-links');
    if (!list) return;
    const seen = new Set();
    list.replaceChildren();
    for (const exhibition of exhibitions) {
      const key = JSON.stringify([exhibition.slug, exhibition.country_id, exhibition.city_en, exhibition.city_ko]);
      if (seen.has(key)) continue;
      seen.add(key);
      const item = document.createElement('li');
      const link = document.createElement('a');
      link.href = exhibitionUrl(exhibition.slug);
      for (const lang of ['ko', 'en']) {
        const text = document.createElement('span');
        text.lang = lang;
        const country = localizedCountryName(normalizeCountryId(exhibition.country_id), lang, '');
        const city = exhibition[`city_${lang}`] || exhibition.city_en || exhibition.city_ko;
        const location = [country, city].filter(Boolean).join(' · ');
        text.textContent = [location, localizedTitle(exhibition, lang)].filter(Boolean).join(' — ');
        link.append(text);
      }
      item.append(link);
      list.append(item);
    }
    if (!list.children.length) {
      list.innerHTML = '<li><span lang="ko">공개된 전시가 아직 없습니다.</span><span lang="en">No public exhibitions yet.</span></li>';
    }
  }

  async normalizeExhibition(exhibition) {
    const countryId = normalizeCountryId(exhibition.country_id);
    let lat = toCoordinate(exhibition.latitude);
    let lng = toCoordinate(exhibition.longitude);

    if (!hasUsableCoordinates(lat, lng)) {
      // Lazy-load cities.js only when coordinate fallback is actually needed
      const fallback = await this.findCityCoordinatesAsync(countryId, exhibition.city_en);
      lat = fallback?.lat ?? null;
      lng = fallback?.lng ?? null;
    }

    if (countryId) this.visitedCountryIds.add(countryId);

    return {
      ...exhibition,
      country_id: countryId,
      resolved_lat: lat,
      resolved_lng: lng,
    };
  }



  async findCityCoordinatesAsync(countryId, cityName) {
    const country = COUNTRY_DATA[countryId];
    if (!country?.iso2 || !cityName) return null;

    const iso2 = country.iso2.toUpperCase();
    const cities = await getCitiesData(iso2);
    const targetName = normalizeName(cityName);
    const match = cities.find((city) => normalizeName(city.name) === targetName);

    return match ? { lat: match.lat, lng: match.lng } : null;
  }

  async loadWorldGeo() {
    try {
      const topo = await d3.json(WORLD_GEO_URL);
      if (!topo || typeof topojson === "undefined") return;

      const geo = topojson.feature(topo, topo.objects.countries);
      this.renderCountries(geo.features || []);
      this.openDeepLinkedExhibition();
    } catch (err) {
      console.warn("Could not load world TopoJSON", err);
      showNotice(document.querySelector('.map-wrapper'), getLang() === 'ko' ? "지도 데이터를 불러오지 못했습니다." : "Failed to load map data.");
    }
  }

  renderCountries(features) {
    this.landGroup.selectAll("path")
      .data(features)
      .enter()
      .append("path")
      .attr("d", this.pathGen)
      .attr("class", (feature) => this.countryClassName(feature))
      .attr("tabindex", 0)
      .attr("role", "button")
      .attr("aria-label", feature => {
        const id = countryIdFromFeature(feature);
        return `${localizedCountryName(id, 'ko', feature.properties?.name)} / ${localizedCountryName(id, 'en', feature.properties?.name)}`;
      })
      .on("keydown", (event) => {
        if (event.key !== "Enter" && event.key !== " ") return;
        event.preventDefault();
        event.stopPropagation();
        event.currentTarget.dispatchEvent(new MouseEvent('click', { bubbles: true }));
      })
      .on("mouseenter", (event, feature) => this.showCountryHover(event, feature))
      .on("mousemove", (event) => this.updateTooltipPos(event))
      .on("mouseleave", () => this.hideTooltip())
      .on("click", (event, feature) => {
        event.stopPropagation();
        this.hideTooltip();

        const countryId = countryIdFromFeature(feature);
        if (this.selectedCountryId === countryId) {
          this.resetView();
        } else {
          this.zoomToCountry(feature);
        }
      });
  }

  countryClassName(feature) {
    const countryId = countryIdFromFeature(feature);
    const visited = countryId && this.visitedCountryIds.has(countryId);

    return `country-path standard-geo${visited ? " country-visited" : ""}`;
  }

  showCountryHover(event, feature) {
    const countryId = countryIdFromFeature(feature);
    const lang = getLang();
    const name = localizedCountryName(countryId, lang, feature.properties?.name);
    const visited = countryId && this.visitedCountryIds.has(countryId);
    const hint = visited
      ? (lang === "ko" ? "전시 기록이 있는 국가입니다" : "Has exhibition records")
      : (lang === "ko" ? "클릭하면 확대됩니다" : "Click to zoom in");

    this.showCountryTooltip(event, name, hint, visited);
  }

  openDeepLinkedExhibition() {
    const targetSlug = new URLSearchParams(window.location.search).get("exhibition");
    if (!targetSlug) {
      this.focusContinent(DEFAULT_CONTINENT);
      return;
    }

    const target = this.exhibitionsData.find((exhibition) => exhibition.slug === targetSlug);
    if (!target?.country_id) return;

    const node = this.landGroup.selectAll(".country-path")
      .filter((feature) => countryIdFromFeature(feature) === target.country_id)
      .node();

    if (node) {
      window.setTimeout(() => this.zoomToCountry(d3.select(node).datum()), 300);
    }
  }

  zoomToCountry(feature) {
    const countryId = countryIdFromFeature(feature);
    const bounds = this.pathGen.bounds(this.countryFocusGeometry(feature));

    if (!countryId || !this.hasFiniteBounds(bounds)) return;

    const [[x0, y0], [x1, y1]] = bounds;
    const bw = x1 - x0;
    const bh = y1 - y0;
    const scale = 0.88 / Math.max(bw / this.width, bh / this.height);
    const tx = this.width / 2 - scale * (x0 + x1) / 2;
    const ty = this.height / 2 - scale * (y0 + y1) / 2;

    this.selectedCountryId = countryId;
    this.regionLoadToken += 1;
    const token = this.regionLoadToken;

    this.landGroup.selectAll(".country-path")
      .classed("country-selected", false)
      .classed("country-dimmed", true)
      .classed("country-hidden", false);

    this.landGroup.selectAll(".country-path")
      .filter((d) => countryIdFromFeature(d) === countryId)
      .classed("country-selected", true)
      .classed("country-dimmed", false);

    this.svg.transition().duration(ZOOM_DURATION).ease(d3.easeCubicInOut)
      .call(this.zoom.transform, d3.zoomIdentity.translate(tx, ty).scale(scale))
      .on("end", () => {
        if (this.selectedCountryId !== countryId) return;

        this.renderCityPins(countryId);
        this.loadCountryRegions(countryId, token).then((rendered) => {
          const stillSelected = this.selectedCountryId === countryId && token === this.regionLoadToken;
          if (rendered && stillSelected) this.hideSelectedCountry(countryId);
        });
      });
  }

  hasFiniteBounds(bounds) {
    return bounds.flat().every((value) => Number.isFinite(value));
  }

  countryFocusGeometry(feature) {
    if (feature.geometry?.type !== "MultiPolygon") return feature;

    const parts = feature.geometry.coordinates.map((coordinates) => ({
      type: "Polygon", coordinates,
    }));
    if (!parts.length) return feature;

    const mainland = parts.reduce((largest, part) =>
      this.pathGen.area(part) > this.pathGen.area(largest) ? part : largest
    );
    const bounds = this.pathGen.bounds(mainland);
    if (!this.hasFiniteBounds(bounds)) return feature;

    const [[x0, y0], [x1, y1]] = bounds;
    // Keep nearby islands (e.g. Corsica), but don't fit distant overseas
    // territories (e.g. French Guiana) into the mainland's zoom extent.
    const padding = Math.max(x1 - x0, y1 - y0);
    const nearby = [mainland];
    const remaining = new Set(parts.filter((part) => part !== mainland));
    const partBounds = new Map(parts.map((part) => [part, this.pathGen.bounds(part)]));
    // Follow neighboring islands as well, so archipelagos remain together.
    for (let index = 0; index < nearby.length; index += 1) {
      const [[left, top], [right, bottom]] = partBounds.get(nearby[index]);
      for (const part of remaining) {
        const candidateBounds = partBounds.get(part);
        if (!this.hasFiniteBounds(candidateBounds)) continue;
        const [[cx0, cy0], [cx1, cy1]] = candidateBounds;
        if (cx1 >= left - padding && cx0 <= right + padding &&
            cy1 >= top - padding && cy0 <= bottom + padding) {
          nearby.push(part);
          remaining.delete(part);
        }
      }
    }

    return { type: "MultiPolygon", coordinates: nearby.map((part) => part.coordinates) };
  }

  hideSelectedCountry(countryId) {
    this.landGroup.selectAll(".country-path")
      .filter((d) => countryIdFromFeature(d) === countryId)
      .classed("country-hidden", true);
  }

  async loadCountryRegions(countryId, token) {
    this.regionsGroup.selectAll("*").remove();

    const country = COUNTRY_DATA[countryId];
    if (!country?.iso2 || typeof topojson === "undefined") return false;

    const iso2 = country.iso2.toLowerCase();

    try {
      const topo = await d3.json(REGIONAL_GEO_URL(iso2));
      if (!topo || token !== this.regionLoadToken) return false;

      const geo = topojson.feature(topo, topo.objects.default);
      const features = geo.features || [];
      if (!features.length) return false;

      this.regionsGroup.selectAll("path")
        .data(features)
        .enter()
        .append("path")
        .attr("class", (feature) => {
          const exhibitions = this.exhibitionsForFeature(countryId, feature);
          const hasExhibition = exhibitions.length > 0;
          return `region-path${hasExhibition ? " region-visited" : ""}`;
        })
        .attr("d", this.planarPathGen)
        .style("opacity", 0)
        .on("mouseenter", (event, feature) => this.showRegionHover(event, countryId, feature))
        .on("mousemove", (event) => this.updateTooltipPos(event))
        .on("mouseleave", () => this.hideTooltip())
        .on("click", (event) => event.stopPropagation())
        .transition().duration(500)
        .style("opacity", 1);

      return true;
    } catch (err) {
      console.warn("Could not load regional data for", iso2, err);
      return false;
    }
  }

  showRegionHover(event, countryId, feature) {
    const lang = getLang();
    const regionNameEn = feature.properties?.name || "Unknown";
    const exhibitions = this.exhibitionsForFeature(countryId, feature);
    const cityKo = exhibitions[0]?.city_ko || null;
    const finalName = lang === "ko" ? (cityKo || regionNameEn) : regionNameEn;
    const hint = exhibitions.length
      ? (lang === "ko" ? `전시 ${exhibitions.length}건` : `${exhibitions.length} exhibition(s)`)
      : "";

    this.showCountryTooltip(event, finalName, hint, exhibitions.length > 0);
  }

  exhibitionsForFeature(countryId, feature) {
    if (!feature) return [];
    const regionName = normalizeName(feature.properties?.name);
    const regionNameEn = normalizeName(feature.properties?.name_en);
    const woeName = normalizeName(feature.properties?.["woe-name"]);

    return this.exhibitionsData.filter((exhibition) => {
      if (exhibition.country_id !== countryId) return false;

      if (hasUsableCoordinates(exhibition.resolved_lat, exhibition.resolved_lng)) {
        if (this.isPointInFeature(feature, exhibition.resolved_lat, exhibition.resolved_lng)) {
          return true;
        }
      }

      const cityEn = normalizeName(exhibition.city_en);
      if (!cityEn) return false;
      return cityEn === regionName || cityEn === regionNameEn || cityEn === woeName;
    });
  }

  isPointInFeature(feature, lat, lng) {
    if (!feature?.geometry?.coordinates) return false;
    const point = [lng, lat];
    const type = feature.geometry.type;

    if (type === "Polygon") {
      return this.isPointInGeoJSONPolygon(feature.geometry.coordinates, point);
    } else if (type === "MultiPolygon") {
      for (const poly of feature.geometry.coordinates) {
        if (this.isPointInGeoJSONPolygon(poly, point)) return true;
      }
    }
    return false;
  }

  isPointInGeoJSONPolygon(coords, point) {
    if (!Array.isArray(coords) || !coords.length) return false;
    if (!this.isPointInPolygonRing(coords[0], point)) return false;
    for (let i = 1; i < coords.length; i++) {
      if (this.isPointInPolygonRing(coords[i], point)) return false;
    }
    return true;
  }

  isPointInPolygonRing(ring, point) {
    if (typeof d3 !== "undefined" && d3.polygonContains) {
      return d3.polygonContains(ring, point);
    }
    const [x, y] = point;
    let inside = false;
    for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
      const xi = ring[i][0], yi = ring[i][1];
      const xj = ring[j][0], yj = ring[j][1];
      const intersect = ((yi > y) !== (yj > y)) &&
        (x < (xj - xi) * (y - yi) / (yj - yi) + xi);
      if (intersect) inside = !inside;
    }
    return inside;
  }

  renderCityPins(countryId) {
    this.pinsGroup.selectAll(".city-pin").remove();

    const exhibitions = this.exhibitionsData.filter((exhibition) =>
      exhibition.country_id === countryId &&
      hasUsableCoordinates(exhibition.resolved_lat, exhibition.resolved_lng)
    );

    if (!exhibitions.length) return;

    const groups = new Map();
    exhibitions.forEach((exhibition) => {
      const key = `${exhibition.resolved_lat},${exhibition.resolved_lng}`;
      const group = groups.get(key) || [];
      group.push(exhibition);
      groups.set(key, group);
    });

    groups.forEach((group) => this.renderPinGroup(group));
  }

  renderPinGroup(group) {
    const exhibition = group[0];
    const point = this.projection([exhibition.resolved_lng, exhibition.resolved_lat]);
    if (!point) return;

    const [px, py] = point;
    if (!Number.isFinite(px) || !Number.isFinite(py)) return;

    const pin = this.pinsGroup.append("g")
      .attr("class", "city-pin")
      .attr("data-px", px)
      .attr("data-py", py)
      .attr("transform", this.pinTransform(px, py))
      .style("cursor", "pointer")
      .on("mouseenter", (event) => this.showPinTooltip(event, group))
      .on("mouseleave", () => this.scheduleTooltipHide())
      .on("click", (event) => {
        event.stopPropagation();
        
        if (isTouchDevice()) {
          const now = Date.now();
          const lastTap = pin.node().dataset.lastTap;
          if (lastTap && now - parseInt(lastTap, 10) < 3000) {
            if (group.length === 1) window.location.href = exhibitionUrl(group[0].slug);
          } else {
            pin.node().dataset.lastTap = now;
            this.showPinTooltip(event, group);
            return;
          }
        } else {
          if (group.length === 1) window.location.href = exhibitionUrl(group[0].slug);
        }
      });

    pin.append("rect")
      .attr("class", "pin-hit-area")
      .attr("x", -14)
      .attr("y", -34)
      .attr("width", 28)
      .attr("height", 36);

    pin.append("path")
      .attr("class", "pin-body")
      .attr("d", "M0,0 C-6,-5 -10,-12 -10,-17 A10,10 0 1,1 10,-17 C10,-12 6,-5 0,0 Z");

    pin.append("circle")
      .attr("class", "pin-inner")
      .attr("cx", 0)
      .attr("cy", -17)
      .attr("r", 4);

    if (group.length > 1) {
      pin.append("circle")
        .attr("class", "pin-count-dot")
        .attr("cx", 8)
        .attr("cy", -24)
        .attr("r", 4);
    }
  }

  pinTransform(px, py) {
    return `translate(${px},${py}) scale(${1 / this.currentK})`;
  }

  updatePinScale() {
    this.pinsGroup.selectAll(".city-pin").each((_, index, nodes) => {
      const el = d3.select(nodes[index]);
      const px = Number(el.attr("data-px"));
      const py = Number(el.attr("data-py"));

      if (Number.isFinite(px) && Number.isFinite(py)) {
        el.attr("transform", this.pinTransform(px, py));
      }
    });
  }

  setupZoom() {
    this.currentK = 1;
    
    const w = this.width;
    const h = this.height;
    const minScale = 0.8;
    const mapY0 = h / 1.5 - (Math.PI * w / 6.5);
    const mapY1 = h / 1.5 + (Math.PI * w / 6.5);

    let extX0 = -w * 0.15;
    let extX1 = w * 1.15;
    let extY0 = mapY0 - h * 0.15;
    let extY1 = mapY1 + h * 0.15;

    // Ensure extent is large enough for the minimum zoom scale
    const reqW = w / minScale;
    const reqH = h / minScale;
    if (extX1 - extX0 < reqW) {
      const diff = (reqW - (extX1 - extX0)) / 2;
      extX0 -= diff;
      extX1 += diff;
    }
    if (extY1 - extY0 < reqH) {
      const diff = (reqH - (extY1 - extY0)) / 2;
      extY0 -= diff;
      extY1 += diff;
    }

    this.zoom = d3.zoom()
      .scaleExtent([minScale, 100])
      .translateExtent([[extX0, extY0], [extX1, extY1]])
      .on("zoom", (event) => {
        this.g.attr("transform", event.transform);

        if (event.transform.k !== this.currentK) {
          this.currentK = event.transform.k;
          this.updatePinScale();
        }
      });

    this.svg.call(this.zoom);
    this.svg.on("dblclick.zoom", null);
    this.svg.on("click", (event) => {
      this.hideTooltip();
      if (!event.defaultPrevented && this.selectedCountryId) this.resetView();
    });
  }

  resetView() {
    this.clearCountryDetail();
    this.hideTooltip();

    this.focusContinent(DEFAULT_CONTINENT);
  }

  clearCountryDetail() {
    this.selectedCountryId = null;
    this.regionLoadToken += 1;

    this.landGroup.selectAll(".country-path")
      .classed("country-selected", false)
      .classed("country-dimmed", false)
      .classed("country-hidden", false);

    this.regionsGroup.selectAll("*").remove();
    this.pinsGroup.selectAll(".city-pin").remove();
  }

  bindControls() {
    this.bindButton("map-zoom-in", () => {
      this.svg.transition().duration(400).call(this.zoom.scaleBy, 1.4);
    });
    this.bindButton("map-zoom-out", () => {
      this.svg.transition().duration(400).call(this.zoom.scaleBy, 0.7);
    });
    this.bindButton("map-reset", () => this.resetView());

    this.chips.forEach((chip) => {
      chip.addEventListener("click", () => {
        this.focusContinent(chip.getAttribute("data-continent"));
      });
    });

    // Scroll "Exhibitions by location" summary to top when opened
    const detailsEl = document.querySelector(".map-exhibition-list");
    if (detailsEl) {
      detailsEl.addEventListener("toggle", () => {
        if (detailsEl.open) {
          // Small delay so the browser finishes expanding before we scroll
          requestAnimationFrame(() => {
            detailsEl.scrollIntoView({ behavior: "smooth", block: "start" });
          });
        }
      });
    }
  }

  bindButton(id, handler) {
    document.getElementById(id)?.addEventListener("click", (event) => {
      event.stopPropagation();
      handler(event);
    });
  }

  focusContinent(id) {
    this.clearCountryDetail();

    this.chips.forEach((chip) => {
      chip.classList.toggle("active", chip.getAttribute("data-continent") === id);
    });

    const cfg = CONTINENTS_CONFIG[id] || CONTINENTS_CONFIG[DEFAULT_CONTINENT];
    const [x, y] = this.projection(cfg.center);
    const transform = d3.zoomIdentity
      .translate(this.width / 2, this.height / 2)
      .scale(cfg.scale)
      .translate(-x, -y);

    this.svg.transition().duration(ZOOM_DURATION)
      .call(this.zoom.transform, transform);
  }

  bindTooltipHover() {
    this.tooltip?.addEventListener("mouseenter", () => clearTimeout(this.hideTimer));
    this.tooltip?.addEventListener("mouseleave", () => this.scheduleTooltipHide());
  }

  showCountryTooltip(event, name, hint, visited = false) {
    if (!this.tooltip) return;
    clearTimeout(this.hideTimer);

    const lang = getLang();
    const badge = lang === "ko" ? (visited ? "방문" : "지역") : (visited ? "VISITED" : "REGION");

    this.tooltip.innerHTML = `
      <div class="tooltip-badge${visited ? " visited" : ""}">${badge}</div>
      <div class="tooltip-title">${escapeHtml(name)}</div>
      ${hint ? `<div class="tooltip-desc">${escapeHtml(hint)}</div>` : ""}
    `;
    this.tooltip.classList.remove("interactive");
    this.showTooltip(event);
  }

  showPinTooltip(event, exhibitions) {
    if (!this.tooltip) return;
    clearTimeout(this.hideTimer);

    const lang = getLang();
    const badge = lang === "ko" ? "전시" : "EXHIBITION";
    const countryName = localizedCountryName(exhibitions[0].country_id, lang, "");
    const cityName = lang === "ko"
      ? (exhibitions[0].city_ko || exhibitions[0].city_en || countryName)
      : (exhibitions[0].city_en || exhibitions[0].city_ko || countryName);
    const links = exhibitions
      .map((exhibition) => this.renderTooltipExhibitionLink(exhibition, lang))
      .join("");

    this.tooltip.innerHTML = `
      <div class="tooltip-badge spot">${badge} ${exhibitions.length > 1 ? `(${exhibitions.length})` : ""}</div>
      <div class="tooltip-desc tooltip-location">
        <svg class="tooltip-location-icon" width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" aria-hidden="true"><path d="M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0z"/><circle cx="12" cy="10" r="3"/></svg>
        ${escapeHtml(cityName)}
      </div>
      <div class="tooltip-ex-list">${links}</div>
    `;
    this.tooltip.classList.add("interactive");
    this.showTooltip(event);
  }

  showTooltip(event) {
    this.tooltip.classList.add("visible");
    this.tooltip.setAttribute("aria-hidden", "false");
    this.updateTooltipPos(event);
  }

  renderTooltipExhibitionLink(exhibition, lang) {
    const title = localizedTitle(exhibition, lang);
    const coverPhoto = this.coverPhotoFor(exhibition);
    const coverUrl = coverPhoto ? (coverPhoto.thumb_url || coverPhoto.webp_url) : null;
    const media = coverUrl
      ? `<img src="${escapeHtml(coverUrl)}" alt="" loading="lazy" />`
      : `<svg class="tooltip-empty-image" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="2" ry="2"></rect><circle cx="8.5" cy="8.5" r="1.5"></circle><polyline points="21 15 16 10 5 21"></polyline></svg>`;

    return `
      <a href="${exhibitionUrl(exhibition.slug)}" class="tooltip-ex-link">
        <div class="tooltip-ex-img">${media}</div>
        <span>${escapeHtml(title)}</span>
      </a>
    `;
  }

  coverPhotoFor(exhibition) {
    if (exhibition.cover_photo) return exhibition.cover_photo;
    const photos = exhibition.photos || [];
    return photos.find((photo) => photo.id === exhibition.cover_photo_id) || photos[0] || null;
  }

  updateTooltipPos(event) {
    if (!this.tooltip || !this.viewport) return;

    const rect = this.viewport.getBoundingClientRect();
    const pointerX = event.clientX - rect.left;
    const pointerY = event.clientY - rect.top;
    const tooltipWidth = this.tooltip.offsetWidth || 0;
    const tooltipHeight = this.tooltip.offsetHeight || 0;

    let x = pointerX + TOOLTIP_OFFSET;
    let y = pointerY + TOOLTIP_OFFSET;

    if (x + tooltipWidth + TOOLTIP_MARGIN > rect.width) {
      x = pointerX - tooltipWidth - TOOLTIP_OFFSET;
    }

    if (y + tooltipHeight + TOOLTIP_MARGIN > rect.height) {
      y = pointerY - tooltipHeight - TOOLTIP_OFFSET;
    }

    x = Math.max(TOOLTIP_MARGIN, Math.min(x, rect.width - tooltipWidth - TOOLTIP_MARGIN));
    y = Math.max(TOOLTIP_MARGIN, Math.min(y, rect.height - tooltipHeight - TOOLTIP_MARGIN));

    this.tooltip.style.transform = `translate3d(${x}px,${y}px,0)`;
  }

  scheduleTooltipHide() {
    clearTimeout(this.hideTimer);
    this.hideTimer = window.setTimeout(() => this.hideTooltip(), TOOLTIP_HIDE_DELAY);
  }

  hideTooltip() {
    clearTimeout(this.hideTimer);
    this.tooltip?.classList.remove("visible", "interactive");
    this.tooltip?.setAttribute("aria-hidden", "true");
  }
}

document.addEventListener("DOMContentLoaded", () => {
  if (document.body?.dataset.page === "map") new WorldMap();
});
