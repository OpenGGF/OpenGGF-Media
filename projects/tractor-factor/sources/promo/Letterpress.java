/*
 * Get the mod's own spinning shed models, icons, mark, and the Sonic 2 display font.
 * This is an isolated product shoot. It neither supplies nor alters gameplay.
 * Alphabet layout follows OpenGGF-Media's Emerald Remix ExtractTitleFont and
 * TitleCardManager. No ROM bytes or decoded pictures belong in the public archive.
 * SPDX-License-Identifier: GPL-3.0-only
 */
package com.openggf.tools;
import java.io.*;
import java.awt.image.BufferedImage;
import javax.imageio.ImageIO;
import java.nio.file.*;
import java.util.*;
import com.openggf.game.GameServices;
import com.openggf.game.sonic2.constants.Sonic2Constants;
import com.openggf.data.Rom;
import com.openggf.util.PatternDecompressor;
import com.openggf.mods.scene.SceneSprite;
import static com.openggf.tools.SafetyFilm.*;
import static com.openggf.configuration.SonicConfiguration.*;

public class Letterpress {
    static Path out;
    static void save(String name,Object o) throws Exception {
        SceneSprite s=(SceneSprite)o;
        BufferedImage image=new BufferedImage(s.width(),s.height(),BufferedImage.TYPE_INT_ARGB);
        image.setRGB(0,0,s.width(),s.height(),s.image().pixels(),0,s.width());
        ImageIO.write(image,"png",out.resolve(name+".png").toFile());
    }
    static void alphabet(Path path) throws Exception {
        try(var r=new Rom()){
            if(!r.open(path.toString()))throw new IOException("Sonic 2 REV01 required");
            var z=PatternDecompressor.nemesis(r,Sonic2Constants.ART_NEM_TITLE_CARD_ADDR);
            var a=PatternDecompressor.nemesis(r,Sonic2Constants.ART_NEM_TITLE_CARD2_ADDR);
            StringBuilder font=new StringBuilder();
            int at=0;
            for(char ch='A';ch<='Z';ch++){
                int fixed="ENOZ".indexOf(ch);
                var src=fixed<0?a:z;
                int ofs=fixed<0?at:fixed*4;
                int w=ch=='I'?8:(ch=='M'||ch=='W'?24:16);
                font.append("= ").append(ch).append('\n');
                for(int y=0;y<16;y++){
                    for(int x=0;x<w;x++){
                        int k=src[ofs+x/8*2+y/8].getPixel(x&7,y&7);
                        font.append(k==0?'.':Character.forDigit(k,16));
                    }
                    font.append('\n');
                }
                if(fixed<0)at+=w/4;
            }
            Files.writeString(out.resolve("alphabet.txt"),font);
        }
    }
    static void accessories(Object scene)throws Exception{
        var view=read(scene,"view");
        save("badge",read(read(view,"marquee"),"badge"));
        var yard=read(view,"yard");
        for(String name:List.of("skyline","lane","cloud","barn","sun"))save(name,read(yard,name));
        var wheels=(Object[])read(yard,"wheels");
        for(int j=0;j<8;j++)save("wheel-"+j,wheels[j]);
        var tractor=((Map<?,?>)read(scene,"fleet")).values().iterator().next();
        var parts=(Object[])read(tractor,"parts");
        for(int i=0;i<parts.length;i++)save("part-"+i,parts[i]);
        var preview=tractor.getClass().getDeclaredMethod("preview",int.class,int.class,int.class,boolean.class,boolean.class);
        preview.setAccessible(true);
        // These are the actual seven progressively equipped machines on our animated catalogue.
        // Six binary decisions in menu order. The final loadout includes the flying pig.
        int[] flags={0,0,2,6,6,22,54};
        for(int i=0;i<=6;i++)for(int tick=0;tick<96;tick++){
            preview.invoke(tractor,i,flags[i],tick,false,false);
            save("turntable/t"+i+"-"+tick,call(tractor,"picture"));
        }
        // Each of the 64 distinct combinations is available to the contact-sheet review.
        for(int i=0;i<64;i++){
            preview.invoke(tractor,6,i,0,false,false);
            save("builds/m"+i,call(tractor,"picture"));
        }
        Object band=read(scene,"band");
        for(String n:List.of("ratchet","quack","thud","honk","circle","star","cursor","moo","oink","level","ignition")){
            short[] pcm=(short[])read(band,n);
            try(OutputStream f=new BufferedOutputStream(Files.newOutputStream(out.resolve("cues/"+n+".raw")))){
                for(short s:pcm){f.write(s);f.write(s>>8);}
            }
        }
    }
    public static void main(String[] a)throws Exception{
        Path base=Path.of(a[0]);
        out=Path.of(a[1]);
        Files.createDirectories(out.resolve("turntable"));
        Files.createDirectories(out.resolve("builds"));
        Files.createDirectories(out.resolve("cues"));
        alphabet(base.resolve("s2.gen"));
        try(var app=new TimeAttackVideoCaptureTool(Path.of("art-profile"),base,400,224,400)){
            var config=GameServices.configuration();
            config.setSessionOverride(SONIC_1_ROM,base.resolve("s1.gen").toString());
            config.setSessionOverride(SONIC_2_ROM,base.resolve("s2.gen").toString());
            config.setSessionOverride(SONIC_3K_ROM,base.resolve("s3k.gen").toString());
            config.setSessionOverride(SONIC_CD_DISC,base.resolve("Sonic CD (USA).chd").toString());
            try(var audio=GameServices.audio().beginLiveCaptureAudio(60)){
                var sink=OutputStream.nullOutputStream();
                var studio=new SafetyFilm(app,audio,sink,sink,new PrintWriter(sink));
                studio.start();
                accessories(studio.scene);
            }
        }
    }
}
