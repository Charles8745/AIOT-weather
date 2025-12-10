"""
SQLite 資料庫管理模組 - 持久化儲存天氣資料
"""
import sqlite3
from pathlib import Path
from typing import Optional, Dict, List, Any
from datetime import datetime, timedelta
from contextlib import contextmanager


class DatabaseManager:
    """SQLite 資料庫管理器"""
    
    def __init__(self, db_path: str = "data.db"):
        self.db_path = Path(db_path)
        self._initialized = False
        self._init_database()
    
    def _init_database(self):
        """初始化資料庫，建立所有資料表"""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            # 天氣預報資料表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS weather_forecasts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    location TEXT NOT NULL,
                    start_time TEXT NOT NULL,
                    end_time TEXT,
                    weather TEXT,
                    pop INTEGER,
                    min_temp REAL,
                    max_temp REAL,
                    comfort TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(location, start_time)
                )
            ''')
            
            # 空氣品質資料表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS aqi_records (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    station_name TEXT NOT NULL,
                    county TEXT,
                    aqi INTEGER,
                    status TEXT,
                    recorded_at TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(station_name, recorded_at)
                )
            ''')
            
            # 觀測資料表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS observations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    station_name TEXT NOT NULL,
                    obs_time TEXT NOT NULL,
                    temperature REAL,
                    humidity REAL,
                    pressure REAL,
                    wind_speed REAL,
                    wind_direction TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(station_name, obs_time)
                )
            ''')
            
            # 天氣警報資料表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS weather_warnings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    warning_type TEXT,
                    content TEXT,
                    affected_areas TEXT,
                    issued_at TEXT,
                    expires_at TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            conn.commit()
            self._initialized = True
    
    @contextmanager
    def _get_connection(self):
        """取得資料庫連線 (Context Manager)"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()
    
    def is_initialized(self) -> bool:
        """檢查資料庫是否已初始化"""
        return self._initialized
    
    # ===== 天氣預報 CRUD =====
    
    def save_forecast(self, location: str, periods: List[Dict[str, Any]]) -> bool:
        """
        儲存天氣預報資料
        
        Args:
            location: 縣市名稱
            periods: 時段資料列表
        """
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                for period in periods:
                    cursor.execute('''
                        INSERT OR REPLACE INTO weather_forecasts 
                        (location, start_time, end_time, weather, pop, min_temp, max_temp, comfort, created_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ''', (
                        location,
                        period.get('start_time'),
                        period.get('end_time'),
                        period.get('weather'),
                        period.get('pop'),
                        period.get('min_temp'),
                        period.get('max_temp'),
                        period.get('comfort'),
                        datetime.now().isoformat()
                    ))
                conn.commit()
            return True
        except Exception as e:
            print(f"儲存天氣預報時發生錯誤: {e}")
            return False
    
    def get_forecast(self, location: str, ttl_seconds: int = 1800) -> Optional[List[Dict[str, Any]]]:
        """
        取得天氣預報資料（檢查 TTL）
        
        Args:
            location: 縣市名稱
            ttl_seconds: 資料有效時間（秒），預設 30 分鐘
        
        Returns:
            有效的預報資料列表，若無資料或已過期則回傳 None
        """
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cutoff_time = (datetime.now() - timedelta(seconds=ttl_seconds)).isoformat()
                
                cursor.execute('''
                    SELECT * FROM weather_forecasts 
                    WHERE location = ? AND created_at > ?
                    ORDER BY start_time ASC
                ''', (location, cutoff_time))
                
                rows = cursor.fetchall()
                if not rows:
                    return None
                
                return [dict(row) for row in rows]
        except Exception as e:
            print(f"讀取天氣預報時發生錯誤: {e}")
            return None
    
    # ===== AQI CRUD =====
    
    def save_aqi(self, records: List[Dict[str, Any]]) -> bool:
        """儲存空氣品質資料"""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                for record in records:
                    cursor.execute('''
                        INSERT OR REPLACE INTO aqi_records 
                        (station_name, county, aqi, status, recorded_at, created_at)
                        VALUES (?, ?, ?, ?, ?, ?)
                    ''', (
                        record.get('station_name') or record.get('sitename'),
                        record.get('county'),
                        record.get('aqi'),
                        record.get('status'),
                        record.get('recorded_at') or record.get('publishtime'),
                        datetime.now().isoformat()
                    ))
                conn.commit()
            return True
        except Exception as e:
            print(f"儲存 AQI 資料時發生錯誤: {e}")
            return False
    
    def get_aqi(self, ttl_seconds: int = 600) -> Optional[List[Dict[str, Any]]]:
        """取得空氣品質資料（檢查 TTL）"""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cutoff_time = (datetime.now() - timedelta(seconds=ttl_seconds)).isoformat()
                
                cursor.execute('''
                    SELECT * FROM aqi_records WHERE created_at > ?
                ''', (cutoff_time,))
                
                rows = cursor.fetchall()
                if not rows:
                    return None
                
                return [dict(row) for row in rows]
        except Exception as e:
            print(f"讀取 AQI 資料時發生錯誤: {e}")
            return None
    
    # ===== 觀測資料 CRUD =====
    
    def save_observation(self, observations: List[Dict[str, Any]]) -> bool:
        """儲存觀測站資料"""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                for obs in observations:
                    cursor.execute('''
                        INSERT OR REPLACE INTO observations 
                        (station_name, obs_time, temperature, humidity, pressure, wind_speed, wind_direction, created_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    ''', (
                        obs.get('station_name'),
                        obs.get('obs_time'),
                        obs.get('temperature'),
                        obs.get('humidity'),
                        obs.get('pressure'),
                        obs.get('wind_speed'),
                        obs.get('wind_direction'),
                        datetime.now().isoformat()
                    ))
                conn.commit()
            return True
        except Exception as e:
            print(f"儲存觀測資料時發生錯誤: {e}")
            return False
    
    def get_observation(self, ttl_seconds: int = 600) -> Optional[List[Dict[str, Any]]]:
        """取得觀測站資料（檢查 TTL）"""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cutoff_time = (datetime.now() - timedelta(seconds=ttl_seconds)).isoformat()
                
                cursor.execute('''
                    SELECT * FROM observations WHERE created_at > ?
                ''', (cutoff_time,))
                
                rows = cursor.fetchall()
                if not rows:
                    return None
                
                return [dict(row) for row in rows]
        except Exception as e:
            print(f"讀取觀測資料時發生錯誤: {e}")
            return None
    
    # ===== 警報 CRUD =====
    
    def save_warnings(self, warnings: List[Dict[str, Any]]) -> bool:
        """儲存天氣警報資料"""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                # 清除舊警報
                cursor.execute('DELETE FROM weather_warnings')
                
                for warning in warnings:
                    cursor.execute('''
                        INSERT INTO weather_warnings 
                        (warning_type, content, affected_areas, issued_at, expires_at, created_at)
                        VALUES (?, ?, ?, ?, ?, ?)
                    ''', (
                        warning.get('warning_type'),
                        warning.get('content'),
                        str(warning.get('affected_areas', [])),
                        warning.get('issued_at'),
                        warning.get('expires_at'),
                        datetime.now().isoformat()
                    ))
                conn.commit()
            return True
        except Exception as e:
            print(f"儲存警報資料時發生錯誤: {e}")
            return False
    
    def get_warnings(self, ttl_seconds: int = 600) -> Optional[List[Dict[str, Any]]]:
        """取得天氣警報資料（檢查 TTL）"""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cutoff_time = (datetime.now() - timedelta(seconds=ttl_seconds)).isoformat()
                
                cursor.execute('''
                    SELECT * FROM weather_warnings WHERE created_at > ?
                ''', (cutoff_time,))
                
                rows = cursor.fetchall()
                if not rows:
                    return None
                
                return [dict(row) for row in rows]
        except Exception as e:
            print(f"讀取警報資料時發生錯誤: {e}")
            return None
    
    # ===== 統計與維護 =====
    
    def get_stats(self) -> Dict[str, int]:
        """取得資料庫統計資訊"""
        stats = {}
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                for table in ['weather_forecasts', 'aqi_records', 'observations', 'weather_warnings']:
                    cursor.execute(f'SELECT COUNT(*) FROM {table}')
                    stats[table] = cursor.fetchone()[0]
        except Exception as e:
            print(f"取得統計資訊時發生錯誤: {e}")
        return stats
    
    def cleanup_old_data(self, days: int = 7) -> int:
        """清理過期資料"""
        deleted = 0
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cutoff_time = (datetime.now() - timedelta(days=days)).isoformat()
                
                for table in ['weather_forecasts', 'aqi_records', 'observations']:
                    cursor.execute(f'DELETE FROM {table} WHERE created_at < ?', (cutoff_time,))
                    deleted += cursor.rowcount
                
                conn.commit()
        except Exception as e:
            print(f"清理過期資料時發生錯誤: {e}")
        return deleted


# 建立全域資料庫管理器實例
db_manager = DatabaseManager()
