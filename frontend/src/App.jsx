
import { createRoot } from 'react-dom/client'
import './App.css'
import Header from './header.jsx'
import Footer from './footer.jsx'


function App() {


  return (
    <div className='navbar'>
      <Header />
      <div className='main' style={{padding:210}}>
          <form >
           
           <div className='container' style={{border:' 2px solid #000000',display: 'flex', flexDirection: 'column', gap: '12px', maxWidth: '300px'}}>
            <div className='container_form'>
            <label>
              Username:
              <input name="username" type='text'required />
            </label>
            <label>
              Password:
              <input name="username" type='text'required />
            </label>
            </div>
            <button  type="submit">Submit</button>
           </div>
          </form>
      </div>
      
          

    
   

      <Footer />
      






    </div>

   
  );
}

createRoot(document.getElementById('root')).render(
  
    <App />
)
