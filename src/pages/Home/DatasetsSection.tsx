type DatasetType = '1G_summary' | '100S_summary';

interface DataFolder {
  id: DatasetType;
  name: string;
  description: string;
  size: string;
  focus: string;
}

interface DatasetsSectionProps {
  selectedFolder: DatasetType;
  onSelectFolder: (folder: DatasetType) => void;
}

const dataFolders: DataFolder[] = [
  {
    id: '1G_summary',
    name: 'ProkIR-1G',
    description: 'Broad dataset of representative prokaryotic genomes from NCBI, covering bacterial and archaeal diversity.',
    size: '13,096 genomes',
    focus: 'Broad phylogenetic coverage - comprehensive analysis'
  },
  {
    id: '100S_summary',
    name: 'ProkIR-100S',
    description: 'Dataset of 100 stains from 51 different bacteria.',
    size: '5,100 genomes',
    focus: 'Same number of genomes per species - balanced representation'
  }
];

function DatasetsSection({ selectedFolder, onSelectFolder }: DatasetsSectionProps) {
  return (
    <section className="datasets-section" id="datasets">
      <h2>Available Datasets</h2>
      <p className="section-intro">
        Choose from our datasets, each designed for different analytical purposes:
      </p>
      
      <div className="datasets-grid">
        {dataFolders.map(folder => (
          <div 
            key={folder.id}
            className={`dataset-card ${selectedFolder === folder.id ? 'active' : ''}`}
            onClick={() => onSelectFolder(folder.id)}
          >
            <div className="dataset-header">
              <h3>{folder.name}</h3>
              <span className="dataset-size">{folder.size}</span>
            </div>
            <p className="dataset-description">{folder.description}</p>
            <div className="dataset-focus">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <circle cx="12" cy="12" r="10"/>
                <path d="M12 6v6l4 2"/>
              </svg>
              <span>{folder.focus}</span>
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}

export default DatasetsSection;
