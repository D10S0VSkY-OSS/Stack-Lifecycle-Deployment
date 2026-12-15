import { Catalog } from "@a2ui/web_core";
import { BASIC_FUNCTIONS } from "@a2ui/web_core/catalogs/basic/v1";
import { CATALOG_ID } from "../endpoints";
import {
  A2uiChart,
  A2uiDataTable,
  A2uiDeploymentCard,
  A2uiKpi,
  A2uiLogExcerpt,
  A2uiPlanSummary,
  A2uiStackCard,
} from "./sld";
import {
  A2uiButton,
  A2uiCheckBox,
  A2uiChoicePicker,
  A2uiDateTimeInput,
  A2uiSlider,
  A2uiTextField,
} from "./inputs";
import {
  A2uiCard,
  A2uiColumn,
  A2uiDivider,
  A2uiIcon,
  A2uiList,
  A2uiModal,
  A2uiRow,
  A2uiTabs,
  A2uiText,
} from "./layout";

export { CATALOG_ID };

// No Image, Video or AudioPlayer (remote media) and no openUrl: surfaces stay inside SLD.
export const sldCatalog = new Catalog(
  CATALOG_ID,
  "1.0",
  [
    A2uiText,
    A2uiIcon,
    A2uiRow,
    A2uiColumn,
    A2uiList,
    A2uiCard,
    A2uiTabs,
    A2uiModal,
    A2uiDivider,
    A2uiButton,
    A2uiTextField,
    A2uiCheckBox,
    A2uiChoicePicker,
    A2uiSlider,
    A2uiDateTimeInput,
    A2uiChart,
    A2uiDataTable,
    A2uiKpi,
    A2uiDeploymentCard,
    A2uiPlanSummary,
    A2uiStackCard,
    A2uiLogExcerpt,
  ],
  BASIC_FUNCTIONS.filter((fn) => fn.name !== "openUrl"),
);
