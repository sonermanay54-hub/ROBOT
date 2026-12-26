from konum_donuk import *
print("=== insan, donuk konum, 300 adim")
for h in (True,False): print(h,{k:v for k,v in kos(lambda r,d:ins(don(r,d,h)),kural(insan()),lambda x,y:math.hypot(x-P[0],y-P[1]),2,4,0,n=300).items() if k!='neden'})
