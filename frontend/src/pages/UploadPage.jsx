// frontend/src/pages/UploadPage.jsx
import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import '../index.css';

const styles = { /* ... paste styles from previous version ... */ };

export default function UploadPage() {
  const [resumeFile, setResumeFile] = useState(null);
  const [candidateId, setCandidateId] = useState(''); // <-- New state for the ID
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState('');
  const navigate = useNavigate();

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!resumeFile && !candidateId) {
      setError("Please either upload a resume OR enter a Candidate ID.");
      return;
    }

    setIsLoading(true);
    setError('');

    const formData = new FormData();
    if (resumeFile) {
        formData.append('resume_file', resumeFile);
    } else if (candidateId) {
        formData.append('candidate_id', candidateId);
    }

    try {
      const response = await fetch('http://localhost:8000/api/recommendations', {
        method: 'POST',
        body: formData,
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || 'An unknown error occurred.');
      
      // Pass the whole response to the results page
      navigate('/results', { state: { responseData: data } });

    } catch (err) {
      setError(err.message);
      setIsLoading(false);
    }
  };

  return (
    <div style={styles.container}>
      <h1 style={styles.header}>LLM-Powered Job Portal </h1>
      <form onSubmit={handleSubmit}>
        <div>
          <label style={styles.label}>Upload a New Resume</label>
          <input style={styles.fileInput} type="file" accept=".pdf" onChange={(e) => { setResumeFile(e.target.files[0]); setCandidateId(''); }}/>
        </div>
        <p style={{textAlign: 'center', fontWeight: 'bold'}}>OR</p>
        <div className='candidate-id-section'>
          <label style={styles.label}>Get Matches for an Existing Candidate ID</label>
          <input className="candidate-id-input" style={styles.textInput} type="text" placeholder="Enter your Candidate ID..." value={candidateId} onChange={(e) => { setCandidateId(e.target.value); setResumeFile(null); }}/>
        </div>
        <button style={styles.button} type="submit" disabled={isLoading}>
          {isLoading ? 'Analyzing...' : 'Find My Matches'}
        </button>
      </form>
      {isLoading && <p>🧠 AI is working... Please wait.</p>}
      {error && <p style={{ color: 'red' }}>Error: {error}</p>}
    </div>
  );
}