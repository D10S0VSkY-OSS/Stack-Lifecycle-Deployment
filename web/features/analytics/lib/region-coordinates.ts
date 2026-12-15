/** Where the common AWS, GCP and Azure regions sit, as [longitude, latitude] of their
 * metro area; unknown codes stay off the map and are listed under it instead. */
type Point = [number, number];

const PLACES: Record<string, Point> = {
  virginia: [-77.5, 39.0], ohio: [-83.0, 40.0], california: [-121.9, 37.4],
  oregon: [-120.5, 45.6], iowa: [-95.9, 41.3], carolina: [-80.0, 33.2],
  texas: [-96.8, 32.8], arizona: [-112.1, 33.4], nevada: [-115.1, 36.2],
  utah: [-111.9, 40.8], losAngeles: [-118.2, 34.1], chicago: [-87.6, 41.9],
  washington: [-119.9, 47.2], wyoming: [-107.1, 41.6], sanAntonio: [-98.5, 29.4],
  montreal: [-73.6, 45.5], toronto: [-79.4, 43.7], calgary: [-114.1, 51.0],
  quebec: [-71.2, 46.8], queretaro: [-100.4, 20.6], saoPaulo: [-46.6, -23.5],
  santiago: [-70.6, -33.4], dublin: [-6.3, 53.3], london: [-0.1, 51.5],
  cardiff: [-3.2, 51.5], paris: [2.35, 48.9], frankfurt: [8.7, 50.1],
  zurich: [8.5, 47.4], stockholm: [18.1, 59.3], gavle: [17.1, 60.7],
  milan: [9.2, 45.5], aragon: [-0.9, 41.6], madrid: [-3.7, 40.4],
  belgium: [3.8, 50.4], netherlands: [6.8, 53.4], amsterdam: [4.9, 52.4],
  finland: [27.0, 60.6], warsaw: [21.0, 52.2], oslo: [10.7, 59.9],
  bahrain: [50.6, 26.1], uae: [54.4, 24.5], dubai: [55.3, 25.3],
  doha: [51.5, 25.3], telAviv: [34.8, 32.1], capeTown: [18.4, -33.9],
  johannesburg: [28.0, -26.2], mumbai: [72.9, 19.1], hyderabad: [78.5, 17.4],
  delhi: [77.2, 28.6], pune: [73.9, 18.5], chennai: [80.3, 13.1],
  hongKong: [114.2, 22.3], taiwan: [120.5, 24.1], tokyo: [139.7, 35.7],
  osaka: [135.5, 34.7], seoul: [127.0, 37.6], singapore: [103.8, 1.35],
  jakarta: [106.8, -6.2], sydney: [151.2, -33.9], melbourne: [145.0, -37.8],
}; // prettier-ignore

const REGIONS: Record<string, keyof typeof PLACES> = {
  // AWS
  "us-east-1": "virginia", "us-east-2": "ohio", "us-west-1": "california",
  "us-west-2": "oregon", "ca-central-1": "montreal", "ca-west-1": "calgary",
  "mx-central-1": "queretaro", "sa-east-1": "saoPaulo", "eu-west-1": "dublin",
  "eu-west-2": "london", "eu-west-3": "paris", "eu-central-1": "frankfurt",
  "eu-central-2": "zurich", "eu-north-1": "stockholm", "eu-south-1": "milan",
  "eu-south-2": "aragon", "me-south-1": "bahrain", "me-central-1": "uae",
  "il-central-1": "telAviv", "af-south-1": "capeTown", "ap-south-1": "mumbai",
  "ap-south-2": "hyderabad", "ap-east-1": "hongKong", "ap-northeast-1": "tokyo",
  "ap-northeast-2": "seoul", "ap-northeast-3": "osaka", "ap-southeast-1": "singapore",
  "ap-southeast-2": "sydney", "ap-southeast-3": "jakarta", "ap-southeast-4": "melbourne",
  // GCP
  "us-central1": "iowa", "us-east1": "carolina", "us-east4": "virginia",
  "us-east5": "ohio", "us-south1": "texas", "us-west1": "oregon",
  "us-west2": "losAngeles", "us-west3": "utah", "us-west4": "nevada",
  "northamerica-northeast1": "montreal", "northamerica-northeast2": "toronto",
  "southamerica-east1": "saoPaulo", "southamerica-west1": "santiago",
  "europe-west1": "belgium", "europe-west2": "london", "europe-west3": "frankfurt",
  "europe-west4": "netherlands", "europe-west6": "zurich", "europe-west8": "milan",
  "europe-west9": "paris", "europe-southwest1": "madrid", "europe-north1": "finland",
  "europe-central2": "warsaw", "asia-east1": "taiwan", "asia-east2": "hongKong",
  "asia-northeast1": "tokyo", "asia-northeast2": "osaka", "asia-northeast3": "seoul",
  "asia-south1": "mumbai", "asia-south2": "delhi", "asia-southeast1": "singapore",
  "asia-southeast2": "jakarta", "australia-southeast1": "sydney",
  "australia-southeast2": "melbourne", "me-west1": "telAviv", "me-central1": "doha",
  "africa-south1": "johannesburg",
  // Azure
  eastus: "virginia", eastus2: "virginia", centralus: "iowa", northcentralus: "chicago",
  southcentralus: "sanAntonio", westus: "california", westus2: "washington",
  westus3: "arizona", westcentralus: "wyoming", canadacentral: "toronto",
  canadaeast: "quebec", mexicocentral: "queretaro", brazilsouth: "saoPaulo",
  northeurope: "dublin", westeurope: "amsterdam", uksouth: "london", ukwest: "cardiff",
  francecentral: "paris", germanywestcentral: "frankfurt", switzerlandnorth: "zurich",
  norwayeast: "oslo", swedencentral: "gavle", italynorth: "milan",
  polandcentral: "warsaw", spaincentral: "madrid", eastasia: "hongKong",
  southeastasia: "singapore", japaneast: "tokyo", japanwest: "osaka",
  koreacentral: "seoul", centralindia: "pune", southindia: "chennai",
  australiaeast: "sydney", australiasoutheast: "melbourne", uaenorth: "dubai",
  southafricanorth: "johannesburg", qatarcentral: "doha", israelcentral: "telAviv",
}; // prettier-ignore

/** [longitude, latitude] of a region code, or null when it is not in the table. */
export function regionPoint(region: string): Point | null {
  const code = region.toLowerCase();
  return Object.hasOwn(REGIONS, code) ? PLACES[REGIONS[code]!]! : null;
}

export const KNOWN_REGIONS = Object.keys(REGIONS);
export const PLACE_POINTS = Object.values(PLACES);
