# Orange Pi Counter: Real-time Object Counting and Tracking System              
                                                                                
A lightweight, embedded-friendly computer vision system designed for real-time  
object counting and tracking using Orange Pi hardware. This solution provides   
background subtraction, object tracking, and counting capabilities optimized for
low-power devices.                                                              
                                                                                
## Why This Repository                                                          
                                                                                
This repository provides a complete, production-ready system for:               
- Real-time video stream processing from IP cameras                             
- Background subtraction for moving object detection                            
- Multi-object tracking with unique identification                              
- Directional counting (entries/exits) with virtual line crossing               
- Local database storage with periodic cleanup                                  
- MQTT integration for event publishing                                         
- Visualization server for real-time monitoring                                 
                                                                                
## Background                                                                   
                                                                                
Built for deployment on Orange Pi single-board computers, this system addresses 
the need for affordable, low-power video analytics in scenarios like:           
- Retail foot traffic analysis                                                  
- Industrial zone monitoring                                                    
- Smart city applications                                                       
- Security perimeter monitoring                                                 
                                                                                
The system uses OpenCV for computer vision tasks and is optimized to run        
efficiently on ARM-based devices with limited resources.                        
                                                                                
## Use Cases                                                                    
                                                                                
1. **Retail Analytics**: Count customers entering/exiting stores in real-time   
2. **Industrial Safety**: Monitor restricted area access and detect suspicious  
movement                                                                        
3. **Traffic Monitoring**: Vehicle counting at intersections or parking lots    
4. **Wildlife Observation**: Track animal movements in conservation areas       
                                                                                
## Quick Start                                                                  
                                                                                
```bash                                                                         
# Install dependencies                                                          
                                                                                
# Run the main counter on a video file                                          
python -m orangepicounter.counter.counting --input your_video.mp4               
                                                                                
# Start the visualization server (port 8000 by default)                         
python -m orangepicounter.main_vis_server                                       
                                                                                


Detailed Installation and Usage                                                 

Prerequisites                                                                   

 • Orange Pi device (or any Linux system with Python 3.8+)                      
 • IP camera with RTSP stream or video file for testing                         
 • MySQL/MariaDB server for data storage                                        

Installation                                                                    

                                                                                
# Clone the repository                                                          
git clone https://github.com/yourusername/orange-pi-counter.git                 
cd orange-pi-counter                                                            
                                                                                
# Install Python dependencies                                                   
                                                                                

Configuration                                                                   

Edit orangepicounter/config.py to set:                                          

 • Database connection parameters                                               
 • MQTT broker settings                                                         
 • Camera RTSP URLs                                                             
 • Processing parameters (frame size, detection thresholds)                     

Running the System                                                              

 1 Main Counter Process:                                                        

                                                                                
python -m orangepicounter.main_cam --camera-ip 192.168.1.100 --camera-mac       
00:11:22:33:44:55                                                               
                                                                                

 2 API Service (for data queries):                                              

                                                                                
python -m orangepicounter.main_api                                              
                                                                                

 3 Visualization Server:                                                        

                                                                                
python -m orangepicounter.main_vis_server --camera-id camera1 --port 8000       
                                                                                

 4 Monitor Service (disk cleanup):                                              

                                                                                
python -m orangepicounter.main_monitor --camera-id camera1                      
                                                                                


Development Progress                                                            

Implemented Features                                                            

 • ✅ Real-time video processing pipeline                                       
 • ✅ Background subtraction with adaptive learning                             
 • ✅ Multi-object tracking with Kalman filtering                               
 • ✅ Directional counting with virtual lines                                   
 • ✅ Database storage with SQLAlchemy                                          
 • ✅ MQTT event publishing                                                     
 • ✅ REST API for data access                                                  
 • ✅ Visualization server with real-time streaming                             
 • ✅ Automatic disk space management                                           

Current Limitations                                                             

 1 Hardware Dependencies: Optimized for Orange Pi but requires manual           
   configuration for other platforms                                            
 2 Camera Support: Currently supports specific RTSP camera models (Tenda,       
   Samsung)                                                                     
 3 Visualization: Basic web interface without advanced analytics                
 4 Scalability: Single-camera processing per instance                           
 5 Configuration: Manual editing of config.py required                          


What This Repository Doesn't Solve                                              

 1 Multi-camera synchronization: No centralized coordination between multiple   
   cameras                                                                      
 2 Advanced analytics: Basic counting only, no demographic analysis or object   
   classification                                                               
 3 Cloud integration: Local processing only, no cloud backup or synchronization 
 4 Mobile apps: The Flutter reference is for data model generation only         
 5 GPU acceleration: CPU-only processing (no CUDA/OpenCL support)               


Contributing                                                                    

Contributions are welcome! Please follow these guidelines:                      

 1 Bug Reports: Include detailed reproduction steps and environment information 
 2 Feature Requests: Describe the use case and why it's valuable                
 3 Pull Requests:                                                               
    • Follow existing code style                                                
    • Include tests for new functionality                                       
    • Update documentation                                                      
    • Maintain backward compatibility                                           

Development Setup                                                               

                                                                                
# Install development dependencies                                              
                                                                                
# Run tests                                                                     
pytest tests/                                                                   
                                                                                
# Generate documentation                                                        
# (Add your documentation generation command here)                              
                                                                                


License                                                                         

This project is licensed under the Apache License 2.0. See the LICENSE file for 
details.                                                                        

