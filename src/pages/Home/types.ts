export interface TaxonomyRow {
  Superdomain: string;
  Domain: string;
  Phylum: string;
  Class: string;
  Order: string;
  Family: string;
  Genus: string;
  Species: string;
  ID: string;
  fullname: string;
  replicon_name: string;
  replicon_type: string;
  'ID-replicon': string;
}

export type DatasetType = '1G_summary' | '100S_summary';
