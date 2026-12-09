import { useState } from 'react';
import { createRoot } from 'react-dom/client';
import Header from './header.jsx';
import Footer from './footer.jsx';

function App() {

  const [isRegisterPage, setIsRegisterPage] = useState(false);

  return (
    <div className='navbar'>
      {/* Header stays mounted and never reloads */}
      <Header />

      <main
        className='main'
        style={{ padding: '70px 160px 70px 120px', display: 'flex', justifyContent: 'center' }}
      >
        <form
          onSubmit={(event) => event.preventDefault()}
          style={{
            padding: '20px 30px',
            display: 'flex',
            flexDirection: 'column',
            gap: '12px',
            width: '240px',
            border: '2px solid #000000',
          }}
        >
          <h2>{isRegisterPage ? 'Create account' : 'Login'}</h2>

          <label>
            Username
            <input name='username' type='text' placeholder='Username' required />
          </label>

          {isRegisterPage && (
            <label>
              Email
              <input name='email' type='email' placeholder='Email' required />
            </label>
          )}

          <label>
            Password
            <input name='password' type='password' placeholder='Password' required />
          </label>

          <div className='button' style={{ padding: '10px 0px 0px 0px' }}>
            <button type='submit'>{isRegisterPage ? 'Register' : 'Submit'}</button>
          </div>

          <p>
            {isRegisterPage ? 'Already have an account? ' : 'New user? '}
            <button
              type='button'
              onClick={() => setIsRegisterPage(!isRegisterPage)}
              style={{
                background: 'none',
                border: 'none',
                color: 'blue',
                textDecoration: 'underline',
                cursor: 'pointer',
                padding: 0,
                font: 'inherit',
              }}
            >
              {isRegisterPage ? 'Login' : 'Register'}
            </button>
          </p>
        </form>
      </main>

      {/* Footer stays mounted and never reloads */}
      <Footer />
    </div>
  );
}



createRoot(document.getElementById('root')).render(<App />);
