// Shared types for the Home Keeper Games tab and card.
//
// The raw shapes match `home_keeper_games/get_state` (see the build spec,
// sections 2 and 5). `utils.normalizeState` turns the raw reply into `Lib`,
// which has arrays in display order.

export type PlayStatus = 'backlog' | 'playing' | 'completed' | 'abandoned';
export type CopyFormat = 'physical' | 'digital' | 'other';
export type Platform =
  | 'ps5' | 'ps4' | 'ps3' | 'ps2' | 'ps1' | 'ps_vita' | 'psp'
  | 'switch2' | 'switch' | 'wii_u' | 'wii' | 'gamecube' | 'n64' | 'snes' | 'nes'
  | '3ds' | 'ds' | 'game_boy_advance' | 'game_boy_color' | 'game_boy'
  | 'xbox_series' | 'xbox_one' | 'xbox_360' | 'xbox'
  | 'dreamcast' | 'saturn' | 'mega_drive' | 'master_system' | 'game_gear'
  | 'pc' | 'other';
export type CopyCondition = 'new' | 'fine' | 'good' | 'fair' | 'poor';

export interface Room {
  id: string;
  name: string;
  area_id: string | null;
  order: number;
}

export interface Unit {
  id: string;
  room_id: string;
  name: string;
  note: string;
  order: number;
}

export interface Shelf {
  id: string;
  unit_id: string;
  name: string;
  order: number;
}

export type TrophyGrade = 'platinum' | 'gold' | 'silver' | 'bronze';

/** The trophies of a PSN game: the percent and the count of each grade. */
export interface Trophies {
  progress: number;
  earned: Record<TrophyGrade, number>;
  defined: Record<TrophyGrade, number>;
}

/** The progress of 1 person on 1 platform of a game. */
export interface ProgressRow {
  play_status: PlayStatus;
  rating: number | null;
  playtime_minutes: number | null;
  started_at: string | null;
  completed_at: string | null;
  last_played_at: string | null;
  completion_count: number;
  /** Absent for a non-admin user who reads the row of another person. */
  review?: string;
  /** Only the PSN sync sets it, null for a PSN game with no trophies. Absent on other rows. */
  trophies?: Trophies | null;
  updated_at: string;
}

/** A play session, as `list_sessions` returns it. */
export interface Session {
  id: string;
  person_id: string;
  game_id: string;
  platform: Platform;
  /** `manual` for `log_session`, `psn` for a PlayStation console. */
  source: string;
  external_id: string | null;
  started_at: string | null;
  ended_at: string | null;
  date: string;
  /** Null while a console session is open. */
  minutes: number | null;
  created_at: string;
  title: string;
}

/** The progress rows of 1 person on a game, by platform. */
export type PlatformRows = Partial<Record<Platform, ProgressRow>>;

export interface Wishlist {
  person_id: string;
  buy: boolean;
  added_at: string;
  /** Absent for a non-admin user who reads the wishlist of another person. */
  todo_uid?: string | null;
  bought: boolean;
}

export interface Game {
  id: string;
  title: string;
  summary: string;
  genres: string[];
  /** Free text, such as 2017-03-03 or 2017. */
  release_date: string;
  franchise: string | null;
  /** The game in IGDB, or null. */
  igdb_id: number | null;
  tags: string[];
  shared_notes: string;
  cover: { kind: 'custom' | 'igdb' | 'none'; file: string | null };
  needs_details: boolean;
  created_at: string;
  updated_at: string;
  wishlist: Wishlist | null;
  /** By person id, then by platform. */
  progress: Record<string, PlatformRows>;
  owned: boolean;
  copy_count: number;
  cover_url: string | null;
}

export interface Copy {
  id: string;
  game_id: string;
  shelf_id: string | null;
  platform: Platform;
  format: CopyFormat;
  storefront: string;
  region: string;
  edition: string;
  steelbook: boolean;
  barcode: string | null;
  condition: CopyCondition | null;
  acquired: string | null;
  acquired_from?: string;
  price?: number | null;
  value?: number | null;
  note: string;
  created_at: string;
}

export interface Loan {
  id: string;
  direction: 'out' | 'in';
  game_id: string;
  copy_id: string | null;
  party?: string;
  person_id: string | null;
  format: CopyFormat | null;
  started: string;
  due: string | null;
  returned: string | null;
  note: string;
  hk_task_id: string | null;
}

export interface PersonSettings {
  share_progress: boolean;
  /** Not in the reply for another person when the viewer is not an admin. */
  wishlist_todo?: string | null;
  yearly_goal: number | null;
}

/** 1 entry of `people` in the `get_state` reply. */
export interface RawPerson extends PersonSettings {
  person_id: string;
  name: string;
  entity_id: string | null;
}

export interface Person {
  id: string;
  name: string;
  share_progress: boolean;
  wishlist_todo: string | null;
  yearly_goal: number | null;
  /** The avatar color, from the person order (`utils.PERSON_COLORS`). */
  color: string;
}

/** The viewer: the person of the Home Assistant user, and the admin flag. */
export interface Me {
  person_id: string | null;
  name: string | null;
  is_admin: boolean;
}

/** The `home_keeper_games/get_state` reply (`projections.project_state`). */
export interface RawState {
  revision: number;
  rooms: Room[];
  units: Unit[];
  shelves: Shelf[];
  games: Game[];
  copies: Copy[];
  loans: Loan[];
  /** The people of Home Assistant, by person id. */
  people: Record<string, RawPerson>;
  me: Me;
  currency: string;
  home_keeper: { tab: boolean };
  /** True when the IGDB keys are set. */
  igdb: boolean;
}

/** The normalized library that every view reads. */
export interface Lib {
  rooms: Room[];
  units: Unit[];
  shelves: Shelf[];
  games: Game[];
  copies: Copy[];
  loans: Loan[];
  people: Person[];
  me: Me;
  currency: string;
  igdb: boolean;
}

/** 1 result of `search_catalog`. */
export interface Candidate {
  igdb_id: number;
  title: string;
  release_year: number | null;
  platforms: string[];
  cover_url: string | null;
  /** The id of the game in the library that has this IGDB game, or null. */
  in_library: string | null;
}

/** The subset of the `hass` object that the tab and the card use. */
export interface HassEntity {
  entity_id: string;
  state: string;
  attributes: Record<string, unknown>;
}

export interface HomeAssistant {
  language?: string;
  locale?: { language?: string };
  states?: Record<string, HassEntity>;
  areas?: Record<string, { area_id: string; name: string }>;
  user?: { id: string; name: string; is_admin: boolean };
  connection: {
    sendMessagePromise<T = unknown>(msg: Record<string, unknown>): Promise<T>;
    subscribeMessage<T = unknown>(
      cb: (msg: T) => void,
      msg: Record<string, unknown>,
    ): Promise<() => void | Promise<void>>;
  };
  fetchWithAuth?: (path: string, init?: RequestInit) => Promise<Response>;
  callApi?: <T = unknown>(method: 'GET' | 'POST' | 'DELETE', path: string, parameters?: Record<string, unknown>) => Promise<T>;
}

/** Host API v1 that the Home Keeper panel gives to the tab. */
export interface TabHost {
  apiVersion: number;
  navigate(path: string, opts?: { replace?: boolean }): void;
  taskLink(taskId: string): string;
  applianceLink(id: string): string;
  /** Open a task in the panel. Home Keeper 0.30 and later. */
  openTask?(taskId: string): void;
  /** Open an appliance in the panel. Home Keeper 0.30 and later. */
  openAppliance?(id: string): void;
  showToast(text: string): void;
}

/** The result of `scan_barcode`. */
export interface ScanResult {
  result: 'added' | 'duplicate' | 'moved' | 'skipped' | 'not_found';
  game: Game | null;
  copy: Copy | null;
  existing_copies: Copy[];
  /** True when the scan added the first copy of a wishlist game. Missing reads as false. */
  from_wishlist?: boolean;
}

/** One row of the `import_csv` reply. */
export interface ImportRow {
  line: number;
  title: string;
  barcode: string | null;
  game_id: string | null;
  action: 'new' | 'existing' | 'title_match' | 'error';
  /** The error text, or '' for a row with no error. */
  message: string;
  /** The fields that an update changes, with the name of the column. */
  changes?: Array<{ field: string; old: string; new: string }>;
}

/** The `import_csv` reply. `rows` holds the first 200 rows; `truncated` says there are more. */
export interface ImportSummary {
  dry_run: boolean;
  counts: Record<string, number>;
  rows: ImportRow[];
  truncated: boolean;
}
