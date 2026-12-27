/*
 * Film Tractor Factor via the packaged application in an isolated working directory.
 * Inputs are an original media library and physical controller recipes in capture.sh.
 * Origin: Roadworthy, OpenGGF Tractor Factor trailer. For the Advent bonus, record the boost key (64), fuel and actual spike breaks. Adapted from the engine's
 * TimeAttackVideoCaptureTool and the controller route in TestTractorFactorExample.
 * SPDX-License-Identifier: GPL-3.0-only
 */
package com.openggf.tools;

import com.openggf.audio.LiveCaptureAudioHandle;
import com.openggf.game.GameServices;
import com.openggf.game.GameMode;
import com.openggf.sprites.playable.AbstractPlayableSprite;
import java.io.*;
import java.lang.reflect.*;
import java.nio.file.*;
import java.util.*;
import static com.openggf.configuration.SonicConfiguration.*;
import static org.lwjgl.glfw.GLFW.*;

public class SafetyFilm {
    static Object read(Object o, String id) throws Exception {
        if (o == null) return null;
        var f = o.getClass().getDeclaredField(id);
        f.setAccessible(true);
        return f.get(o);
    }
    static Object call(Object o, String id) throws Exception {
        var m = o.getClass().getDeclaredMethod(id);
        m.setAccessible(true);
        return m.invoke(o);
    }
    static int num(Object o, String id) throws Exception {
        return o == null ? -1 : (int) read(o,id);
    }
    static int bit(boolean b) { return b ? 1 : 0; }
    static int bit(Object o, String id) throws Exception { return bit(Boolean.TRUE.equals(read(o,id))); }
    static String page(Object s) throws Exception { return String.valueOf(read(s,"page")); }
    static final int R=1, D=2, L=4, U=8, JUMP=16, OK=32;
    final TimeAttackVideoCaptureTool app;
    final int[] keys;
    final LiveCaptureAudioHandle lease;
    final OutputStream picture, wav;
    final PrintWriter csv;
    final short[] samples;
    final byte[] bytes;
    int held=0,frame=-1;
    Object scene;
    String status="";
    SafetyFilm(TimeAttackVideoCaptureTool app,LiveCaptureAudioHandle lease,OutputStream picture,
            OutputStream wav, PrintWriter csv) {
        this.app=app;this.lease=lease;this.picture=picture;this.wav=wav;this.csv=csv;
        samples=new short[lease.maxStereoFramesPerPacket()*2];
        bytes=new byte[samples.length*2];
        var config=GameServices.configuration();
        keys=new int[]{config.getInt(RIGHT),config.getInt(DOWN),config.getInt(LEFT),
                config.getInt(UP),config.getInt(P1_A),GLFW_KEY_ENTER,GLFW_KEY_X};
        csv.println("frame,presentation,input,page,mode,zone,act,area,stage,tx,x,y,sx,sy,camx,camy,vx,vy,speed,angle,air,roll,hurt,dead,rings,collected,installed,guards,visit,part,cover,choosing,turn,circle,side,inspection,samples,firing,fuel,hits");
    }
    AbstractPlayableSprite player() {
        var c=GameServices.cameraOrNull();
        return c!=null && app.engine().getCurrentGameMode()==GameMode.LEVEL ? c.getFocusedSprite() : null;
    }
    void step(int mask) throws Exception {
        for(int i=0;i<keys.length;i++) if(((mask^held)&(1<<i))!=0)app.key(keys[i],(mask&(1<<i))!=0);
        held=mask;
        app.frame();
        int n=lease.drainPresentationFrame(samples);
        if(frame<0)return;
        for(int i=0;i<n*2;i++){bytes[2*i]=(byte)samples[i];bytes[2*i+1]=(byte)(samples[i]>>>8);}
        wav.write(bytes,0,n*4);
        picture.write(app.pixels());
        if(scene==null) scene=app.openScene();
        var tour=read(scene,"tour");
        var f=tour==null?null:call(tour,"current");
        var field=read(f,"area");
        var run=read(scene,"run");
        var g=read(run,"garage");
        var p=player();
        var c=GameServices.cameraOrNull();
        int x=p==null?-1:p.getCentreX(),y=p==null?-1:p.getCentreY();
        int cx=p==null?0:c.getX(),cy=p==null?0:c.getY();
        var nitro=read(g,"nitro");
        int hit=num(read(run,"scrap"),"count");
        int visit=num(g,"visit"),inspection=num(scene,"inspection");
        String state=page(scene)+"/"+app.engine().getCurrentGameMode()+"/"+field+"/"+num(f,"act")
                +"/"+num(g,"installed")+"/"+bit(g,"choosing");
        if(!state.equals(status)||visit==47||inspection==55||frame%600==0){
            System.out.printf("f=%d %s center=%d,%d ring=%d crop=%d visit=%d inspection=%d%n",
                frame,state,x,y,p==null?-1:p.getRingCount(),num(g,"collected"),visit,inspection);
            status=state;
            csv.flush();
        }
        csv.println(frame+","+app.frameNumber()+","+mask+","+page(scene)+","+app.engine().getCurrentGameMode()
            +","+num(f,"zone")+","+num(f,"act")+","+field+","+read(f,"game")+","+num(scene,"tick")
            +","+x+","+y+","+(x-cx)+","+(y-cy)+","+cx+","+cy+","+(p==null?"0,0,0,0,0,0,0,0,-1":
                p.getXSpeed()+","+p.getYSpeed()+","+p.getGSpeed()+","+(p.getAngle()&255)+","+bit(p.getAir())+","
                +bit(p.getRolling())+","+bit(p.isHurt())+","+bit(p.getDead())+","+p.getRingCount())
            +","+num(g,"collected")+","+num(g,"installed")+","+num(g,"guards")+","+visit+","+num(g,"job")
            +","+bit(g,"cover")+","+bit(g,"choosing")+","+num(g,"turn")+","+num(g,"circleTicks")
            +","+num(run,"side")+","+inspection+","+n+","+num(nitro,"firing")+","+num(nitro,"fuel")+","+hit);
        frame++;
    }
    void waitFor(int n) throws Exception { for(int i=0;i<n;i++)step(0); }
    void press(int key) throws Exception { step(key);step(0); }
    void start() throws Exception {
        waitFor(350); press(OK);
        for(int i=0;i<180&&app.engine().getCurrentGameMode()!=GameMode.MASTER_TITLE_SCREEN;i++)step(0);
        if(app.engine().getCurrentGameMode()!=GameMode.MASTER_TITLE_SCREEN)throw new IllegalStateException("master title");
        waitFor(80); press(U); press(R); press(R); press(OK); waitFor(30);
        List<?> rows=(List<?>)call(app,"extrasLabels");
        int row=rows.indexOf("Tractor Factor");
        System.out.println("Extras row "+row+" keys="+Arrays.toString(keys));
        if(row<0)throw new IllegalStateException("Not bundled "+rows);
        for(int i=0;i<row;i++)press(D);
        press(OK);
        for(int i=0;i<120 && app.engine().getCurrentGameMode()!=GameMode.MOD_SCENE;i++) step(0);
        scene=app.openScene();
        if(scene==null || !scene.getClass().getName().equals("tractor.TractorScene"))
            throw new IllegalStateException("Wrong scene "+scene);
        int count=((List<?>)read(read(scene,"tour"),"fields")).size();
        System.out.println("Available entrances "+count);
        if(count!=136)throw new IllegalStateException("Need the four originals");
        frame=0;
    }
    void route(String area,int act,int frames,String choices,int wait,int delay,String script) throws Exception {
        start(); waitFor(wait); press(OK);waitFor(8);
        if(!"SHED".equals(page(scene)))throw new IllegalStateException("shed");
        var tour=read(scene,"tour");
        for(int n=0;!read(call(tour,"current"),"area").equals("zone."+area);n++){
            if(n>=43)throw new IllegalArgumentException(area);
            press(R);
        }
        if(act>0){press(D);for(int i=0;i<act;i++)press(R);press(U);}
        if(!choices.equals("auto")){press(U);press(R);press(D);}
        waitFor(8);press(OK);
        String[] options=choices.split(":");
        int readFrames=options.length>1?Integer.parseInt(options[1]):74;
        int still=0,boost=0,choice=0,world=0,after=0;
        boolean cleared=false;
        while(world<frames){
            var g=read(read(scene,"run"),"garage");
            if("FAILED".equals(page(scene)))throw new IllegalStateException("zone load");
            if("INSPECTION".equals(page(scene)))cleared=true;
            if(bit(g,"choosing")==1){
                int slot=num(g,"job");
                if(choice==delay && (choices.charAt(slot)=='P')!=(bit(g,"cover")==1))step(R);
                else if(choice>=delay+(slot==2?readFrames:3))press(OK);
                else step(0);
                choice++;
                continue;
            }
            choice=0;
            var p=player();
            if(p==null||!"DRIVING".equals(page(scene))) {
                if(frame>frames+2100)throw new IllegalStateException("timed out outside level");
                step(0);continue;
            }
            if(cleared && ++after>300)return;
            if(p.getDead()&&world>240){waitFor(35);return;}
            int x=p.getCentreX(),y=p.getCentreY();
            if(still>6&&boost==0&&!p.getAir())boost=22;
            int mask=R|(boost>0?JUMP:0);
            if(script.equals("coast")) mask=R;
            if(script.equals("hold"))mask=0;
            if(script.startsWith("@")){
                for(String a:script.substring(1).split(";")){
                    var t=a.split(":");
                    if(world>=Integer.parseInt(t[0])&&world<Integer.parseInt(t[1]))mask=Integer.parseInt(t[2]);
                }
            }
            step(mask);
            if(boost>0)boost--;
            still=p.getCentreX()==x&&p.getCentreY()==y?still+1:0;
            world++;
        }
    }
    public static void main(String[] a) throws Exception {
        Path root=Path.of(a[0]).toAbsolutePath(), dest=Path.of(a[1]).toAbsolutePath();
        int width=Integer.parseInt(a[2]);
        Files.createDirectory(dest);
        try(var app=new TimeAttackVideoCaptureTool(Path.of("profile-data"),root,width,224,width)){
            var config=GameServices.configuration();
            config.setSessionOverride(SONIC_1_ROM,root.resolve("s1.gen").toString());
            config.setSessionOverride(SONIC_2_ROM,root.resolve("s2.gen").toString());
            config.setSessionOverride(SONIC_3K_ROM,root.resolve("s3k.gen").toString());
            config.setSessionOverride(SONIC_CD_DISC,root.resolve("Sonic CD (USA).chd").toString());
            config.setSessionOverride(AUDIO_MUSIC_VOLUME,0);
            config.setSessionOverride(AUDIO_HUB_MUSIC_VOLUME,0);
            config.setSessionOverride(AUDIO_SFX_VOLUME,100);
            Process encoder=new ProcessBuilder("ffmpeg","-nostdin","-v","error","-f","rawvideo","-pix_fmt","rgba",
                    "-s",width+"x224","-framerate","60","-i","pipe:0","-filter_threads","1","-vf","vflip",
                    "-c:v","ffv1","-threads","2","-level","3","-g","1","-pix_fmt","bgr0",dest.resolve("film.mkv").toString())
                .redirectError(ProcessBuilder.Redirect.INHERIT).start();
            try(var audio=GameServices.audio().beginLiveCaptureAudio(60);
                var video=new BufferedOutputStream(encoder.getOutputStream(),1<<20);
                var raw=new BufferedOutputStream(Files.newOutputStream(dest.resolve("native.s16")));
                var log=new PrintWriter(Files.newBufferedWriter(dest.resolve("state.csv")))){
                Files.writeString(dest.resolve("sample-rate.txt"),audio.sampleRate()+"\n");
                var f=new SafetyFilm(app,audio,video,raw,log);
                f.route(a[3],Integer.parseInt(a[4]),Integer.parseInt(a[5]),a[6],Integer.parseInt(a[7]),Integer.parseInt(a[8]),a[9]);
                log.flush();
                if(log.checkError()) throw new IOException("state log was not written");
            } finally {if(encoder.waitFor()!=0)throw new IOException("FFV1 encode failed");}
        }
    }
}
