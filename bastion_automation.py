import subprocess
import json
import time
import re
import shlex
import sys
from datetime import datetime
from oci_bastion import create_bastion_session,is_session_active

def replace_keywords(match,index):
    key = match.group(1)  
    if key in config["accounts"][index]:
        return str(config["accounts"][index][key])
    raise ValueError(match.group(0)," match not found")

try:
    with open("bastion.json") as f:
        config = json.load(f)
    
    delay=config["delay_in_seconds"]
    max_bastion_cycle=config["no_of_bastions_cycle"]
    max_ssh_retry_tunnel=config["max_retry_for_ssh_tunneling"]
    valid_arg_passed = False
    index=0
    if len(sys.argv) > 1:
        index=next((i for i, item in enumerate(config["accounts"]) if item["name"] == sys.argv[1]),-1)
        
        if index == -1 :
            errmsg = "No Match found for " +sys.argv[1] +  " in config "
            raise ValueError(errmsg)  
        else:
            valid_arg_passed = True

    if not valid_arg_passed:
        if len(config["accounts"]) > 1:
            print("More than 1 account found:")
            for acc in config["accounts"]:
                print(acc["name"])
            selected_account=input("Please choose an account to proceed - ")
            index=next((i for i, item in enumerate(config["accounts"]) if item["name"] == selected_account),-1)
            if index == -1 :
                errmsg = selected_account + " Not found"
                raise ValueError(errmsg)
        else:
            index=0
    try:
        
        bastion_session = config["accounts"][index]["bastion_session"]
        bastion_cycle=0
        while bastion_cycle < max_bastion_cycle :
            proceed_for_new_bastion = True
            if bastion_session:
                proceed_for_new_bastion = not is_session_active(bastion_session,config,index)
            if proceed_for_new_bastion:
                if bastion_cycle > 0:
                    print(f"\n{datetime.now().strftime('%d-%b %H:%M:%S')} - Creating the bastion session - {bastion_cycle}/{max_bastion_cycle} time")
                bastion_session=create_bastion_session(config,index)
            else:
                print(f"{datetime.now().strftime('%d-%b %H:%M:%S')} - Retaing existing session..")
                print(f"{datetime.now().strftime('%d-%b %H:%M:%S')} - Bastion - ",bastion_session)
                if bastion_cycle > 0:
                    bastion_cycle -=1
            ssh_command=re.sub(r"<([^>]+)>",lambda m:replace_keywords(m,index), config["accounts"][index]["ssh_template"])
            ssh_command=ssh_command.replace('{session}',bastion_session)
            print(f"{datetime.now().strftime('%d-%b %H:%M:%S')} - SSH Command: \n",ssh_command)
            if max_ssh_retry_tunnel > 0:
                retries=0
                while retries < max_ssh_retry_tunnel:
                    try:
                        if retries > 0:
                            print(f"{datetime.now().strftime('%d-%b %H:%M:%S')} - Restarting SSH tunnel...")  
                        else:
                            print(f"{datetime.now().strftime('%d-%b %H:%M:%S')} - Starting SSH tunnel...") 
                        if sys.platform.startswith("win"):                      
                            result = subprocess.run(
                                    ssh_command,
                                    stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE,
                                    text=True,
                                    shell=True
                                )      
                        else:
                            result = subprocess.run(
                                     shlex.split(ssh_command),
                                    stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE,
                                    text=True
                                )    
       
                        if  "Permission denied (publickey)" in result.stderr:
                            print(f"{datetime.now().strftime('%d-%b %H:%M:%S')} - Permission denied, retrying in {delay} seconds... (Attempt {retries+1}/{max_ssh_retry_tunnel})")
                            time.sleep(delay)
                        elif "Could not resolve hostname " in result.stderr:
                            retries = max_ssh_retry_tunnel
                            time.sleep(delay)
                            print(f"{datetime.now().strftime('%d-%b %H:%M:%S')} - Error : ",result.stderr)
                            break                   
                        elif result.stderr:
                            print(f"{datetime.now().strftime('%d-%b %H:%M:%S')} - Error : ",result.stderr,f" , retrying in {delay} seconds... (Attempt {retries+1}/{max_ssh_retry_tunnel})")
                            time.sleep(delay)
                            if "closed by remote host" in result.stderr:
                                if is_session_active(bastion_session,config,index):

                                   break
                                else:
                                    retries = max_ssh_retry_tunnel


                        else:
                            print("")
                        retries += 1
                        if retries > max_ssh_retry_tunnel:
                            print(f"{datetime.now().strftime('%d-%b %H:%M:%S')} - Max retries reached. SSH failed.")
                            break
                    except Exception as e:
                        print(f"{datetime.now().strftime('%d-%b %H:%M:%S')} - Error during SSH tunneling:", str(e))
                        retries=max_ssh_retry_tunnel
                        bastion_cycle=max_bastion_cycle   
                bastion_cycle +=1
            else:
                bastion_cycle=max_bastion_cycle
             
                    

    except Exception as e:
        print(f"{datetime.now().strftime('%d-%b %H:%M:%S')} - Error creating bastion:", str(e))
    print("*****End of the process*****")
except ValueError as e:
    print(e)