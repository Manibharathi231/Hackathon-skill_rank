// frontend/src/pages/ResultsPage.jsx
import { useLocation, Link } from 'react-router-dom';
import '../index.css';

const styles = { /* ... paste styles from previous version ... */ };

export default function ResultsPage() {
  const location = useLocation();
  const responseData = location.state?.responseData;
  
  const recommendations = responseData?.recommendations || [];
  const newCandidateId = responseData?.new_candidate_id;

  return (
    <div style={styles.container}>
      <h1 style={styles.header}>Your Top Job Matches</h1>
      <Link to="/">&larr; Start Over</Link>

      {/* Display the new candidate ID if it exists */}
      {newCandidateId && (
        <div style={{ padding: '1rem', marginTop: '1rem', border: '1px solid #28a745', backgroundColor: '#e9f7ef', borderRadius: '8px' }}>
          <p><strong>Success!</strong> Your new Candidate ID is <strong>{newCandidateId}</strong>. Use this ID to get your matches faster next time!</p>
        </div>
      )}

      <div style={{ marginTop: '2rem' }}>
        {recommendations.length > 0 ? (
          recommendations.map((rec, index) => (
            <div key={index} style={{ border: '1px solid #ddd', padding: '1rem', marginBottom: '1rem', borderRadius: '8px' }}>
              <h3>{rec.job_title}</h3>
              <p><strong>Match Score: {rec.match_score}%</strong></p>
              <p><strong>✅ Matching Skills:</strong> {rec.matching_skills.join(', ')}</p>
              <p><strong>❌ Missing Skills:</strong> {rec.missing_skills.join(', ')}</p>
            </div>
          ))
        ) : (
          <p>No recommendations found. Please go back and upload a resume or enter a valid ID.</p>
        )}
      </div>
    </div>
  );
}