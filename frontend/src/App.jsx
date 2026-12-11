import { useState } from 'react'
import AppLayout from "./AppLayout.jsx";
import './App.css'
import { BrowserRouter, Routes, Route, Link, NavLink, useNavigate } from 'react-router-dom';
import Pantry from './pages/Pantry.jsx';
import Recipes from './Recipes.jsx';
import Home from './pages/Home.jsx';
import GroceryList from './GroceryList.jsx'
import Login from './pages/login.jsx';
import AuthCallback from "./pages/AuthCallback.jsx";
import Expirations from "./Expirations.jsx";
import Sustainability from "./pages/Sustainability.jsx";
import Nutrition from "./pages/Nutrition.jsx";

function App() {

 return (
  <BrowserRouter basename="/">
    <Routes>
      <Route path="/auth/callback" element={<AuthCallback />} />

      <Route element={<AppLayout />}>
        <Route path="/" element={<Home />} />
        <Route path="/pantry" element={<Pantry />} />
        <Route path="/sustainability" element={<Sustainability />} />
        <Route path="/nutrition" element={<Nutrition />} />
        <Route path="/recipes" element={<Recipes />} />
          <Route path="/expirations" element={<Expirations />} />
          <Route path="/grocerylist" element={<GroceryList />} />
        <Route path="/login" element={<Login />} />
      </Route>
    </Routes>
  </BrowserRouter>
);
}

export default App
