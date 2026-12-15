import './style.css';
import type { ReactNode } from 'react';
export const metadata = {title:'SENTRIQ | Financial Crime Intelligence',description:'Financial network investigation research prototype'};
export default function Layout({children}:{children:ReactNode}){return <html lang="en"><body>{children}</body></html>}