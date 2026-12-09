
import { createRoot } from 'react-dom/client'
import './App.css'
import Header from './header.jsx'
import Footer from './footer.jsx'


function App() {


  return (
    <div className='navbar'>
      <Header />
      <main style={{backgroundColor:'#ffffff',margin:200, padding:'0px 380px'}}>
        <div style={{borderWidth:10,border:'2px solid #000000',padding:'52px '}} >
          <h2>Login</h2>
          <form >
            <label>
              Username:
              <input name="username" type='text'required />
            </label>
            <label>
              Password:
              <input name="username" type='text'required />
            </label>
            <button type="submit">Submit</button>

          </form>


        </div>
      </main>

      <Footer />
      






    </div>

   
  );
}

createRoot(document.getElementById('root')).render(
  
    <App />
)
